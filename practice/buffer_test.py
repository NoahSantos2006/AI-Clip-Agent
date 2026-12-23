import os
import requests
from dotenv import load_dotenv
from pathlib import Path
import base64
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

def buffer_request(query: str, variables: dict = {}) -> str:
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

if __name__ == "__main__":

    
    test_path = Path(r"render/twitch：clips-2296555604_0.0-22.0.mp4")

    asset = upload_video(path=Path(test_path))
    query = """
    mutation CreatePost ($channelId: ChannelId!, $assetId: AssetId!){
        createPost(input: {
            channelId: $channelId
            schedulingType: automatic
            mode: addToQueue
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
    resp = buffer_request(query=query, variables={
        "assetId": asset["id"],
        "channelId": YOUTUBE_CHANNEL_ID
    })
    print(resp)

    