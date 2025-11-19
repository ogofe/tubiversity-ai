from fastapi.responses import JSONResponse
from fastapi.routing import APIRouter
from helpers import humanize_date
from helpers import youtube





router = APIRouter(tags=['Videos'])


# @router.get('/search', summary='Youtube API Status', description='Find videos on youtube')
@router.post('/search', summary='Youtube API Status', description='Find videos on youtube')
def search_videos(query: str):
    try:
        print("fetching videos for", query)
        videos = youtube.get_youtube_videos(query)
        return JSONResponse(content={'query': query, 'results': videos}, status_code=200)
    except Exception as error:
        print("An error occurred:", str(error))
        payload = {
            'status': 'error',
            'data': None,
            'error': {
                'code': 500,
                'message': str(error),
                }
            }
        return JSONResponse(content=payload, status_code=500)




@router.get('/{video_id}', summary="Get Video Details", description="Retrieve details of a specific video by its ID")
def get_video_details(video_id: str):
    try:
        video_details = youtube.get_video_details(video_id)
        return JSONResponse({'video_id': video_id, 'details': video_details}, status_code=200)
    except Exception as error:
        payload = {
            'status': 'error',
            'data': None,
            'error': {
                'code': 500,
                'message': str(error),
                }
            }
        return JSONResponse(content=payload, status_code=500)

    


@router.get('/{video_id}/comments', summary="Fetch video comments", description="Retrieve top-level comments for a video")
def get_video_comments(video_id: str, max_results: int = 50):
    comments = youtube.get_video_comments(video_id, max_results)
    return JSONResponse(content={"video_id": video_id, "comments": comments}, status_code=200)


@router.get('/{video_id}/transcript', summary="Fetch video transcript", description="Retrieve the transcript text of a video if available")
def get_video_transcript(video_id: str):
    """
    Retrieve the transcript text of a specific YouTube video.
    """
    try:
        transcript = youtube.get_video_transcript(video_id)
        return JSONResponse(content={"video_id": video_id, "transcript": transcript}, status_code=200)
    except Exception as error:
        payload = {
            'status': 'error',
            'data': None,
            'error': {
                'code': 500,
                'message': str(error),
                }
            }
        return JSONResponse(content=payload, status_code=500)

@router.get('/{video_id}/metrics', summary="Fetch video metrics", description="Retrieve detailed metrics for engagement and video metadata")
def get_video_metrics(video_id: str):
    """
    Retrieve detailed metrics for a specific YouTube video.
    """
    try:
        metrics = youtube.get_video_metrics(video_id)
        return JSONResponse(content={"video_id": video_id, "metrics": metrics}, status_code=200)
    except Exception as error:
        payload = {
            'status': 'error',
            'data': None,
            'error': {
                'code': 500,
                'message': str(error),
                }
            }
        return JSONResponse(content=payload, status_code=500)