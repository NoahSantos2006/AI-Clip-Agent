import os
import requests
from dotenv import load_dotenv
from pathlib import Path
import base64
import logging
logger = logging.Logger(__name__)
load_dotenv()
BUFFER_API_KEY = os.getenv("BUFFER_API_KEY")
ORGANIZATION_ID = os.getenv("ORGANIZATION_ID")
YOUTUBE_CHANNEL_ID = os.getenv("BUFFER_YOUTUBE_CHANNEL_ID")

# bescause tus upload rules say we must convert upload-metadata headers to base64
def b64(text):
    byte_data = text.encode()
    base64_bytes = base64.b64encode(byte_data)
    base64_string = base64_bytes.decode("utf-8")
    return base64_string

def buffer_request(query: str, variables: dict = {}) -> dict:
    response = requests.post(
        "https://api.buffer.com",
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {BUFFER_API_KEY}"
        },
        json={
            "query": query,
            "variables": {
                "channelId": variables['channelId'],
                "assetId": variables['assetId']
            }
        }
    )
    response.raise_for_status()
    return response.json()

def upload_video(path: Path):

    response = requests.post(
        "https://uploads.buffer.com/uploads",
        headers={
            "Authorization": f"Bearer {BUFFER_API_KEY}",
            "Tus-Resumable": "1.0.0",
            "Content-Type": "application/offset+octet-stream",
            "Upload-Length": str(path.stat().st_size),
            "Upload-Metadata": f"filename {b64(path.name)},organizationId {b64(ORGANIZATION_ID)}"
        },
        data=path.read_bytes()
    )

    response.raise_for_status()
    return response.json()

def add_youtube_video_to_queue(query: str, asset: dict, video_path: Path, metadata: dict) -> dict:

    asset = upload_video(path=video_path)
    # categoryId: 24 just means the entertainment category for youtube
    query = """
    mutation CreatePost ($channelId: ChannelId!, $assetId: AssetId!, $caption: String!){
        createPost(input: {
            channelId: $channelId
            schedulingType: automatic
            mode: addToQueue
            text: $text
            assets: [
                {
                    video: {
                        id: $assetId
                    }
                }
            ]
            metadata: { youtube: { title: "Test clip", categoryId: "24" } }
        }) {
            ... on PostActionSuccess {
                post {
                    id
                    text
                    dueAt
                    assets {
                        source
                    }
                }
            }
            ... on MutationError {
                message
            }
        }
    }
    """

    # need to implement metadata: dict 
    resp = buffer_request(query=query, variables={
        "assetId": asset["id"],
        "channelId": YOUTUBE_CHANNEL_ID,
        "caption": metadata["caption"],
        "title": metadata["title"]
    })
    return resp