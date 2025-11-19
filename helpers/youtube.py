from googleapiclient.discovery import build
from youtube_transcript_api import YouTubeTranscriptApi, TranscriptsDisabled, NoTranscriptFound
from helpers import humanize_date
import numpy as np
import os

YOUTUBE_API_KEY = os.getenv("YOUTUBE_API_KEY", "")


def get_youtube_client():
    return build('youtube', 'v3', developerKey=YOUTUBE_API_KEY)


def get_youtube_videos(query: str, max_results: int = 10):
    """
    Search for users based on a query string
    """
    yt_client = get_youtube_client()
    print("Searching YouTube for:", query)

    request = yt_client.search().list(
        part="snippet",
        q=query,
        type="video",
        maxResults=max_results
    )
    response = request.execute()
    
    videos = []
    for item in response.get("items", []):
        videos.append({
            "title": item["snippet"]["title"],
            "videoId": item["id"]["videoId"],
            "url": f"https://www.youtube.com/watch?v={item['id']['videoId']}",
            "channelTitle": item["snippet"]["channelTitle"],
            "thumbnail": item["snippet"]["thumbnails"]["high"]["url"],
            "publishedAt": item["snippet"]["publishedAt"],
        })

    print(f"Found {len(videos)} videos for query: {query}")
    return videos


def get_video_details(video_id: str):
    """
    Retrieve details of a specific video by its ID
    """
    yt_client = get_youtube_client()

    request = yt_client.videos().list(
        part="snippet,contentDetails,statistics",
        id=video_id
    )
    response = request.execute()

    if not response.get("items"):
        return {'error': 'Video not found'}

    item = response["items"][0]
    video_details = {
        "title": item["snippet"]["title"],
        "description": item["snippet"]["description"],
        "channelTitle": item["snippet"]["channelTitle"],
        "publishedAt": item["snippet"]["publishedAt"],
        "viewCount": item["statistics"].get("viewCount", 0),
        "likeCount": item["statistics"].get("likeCount", 0),
        "commentCount": item["statistics"].get("commentCount", 0),
        "duration": humanize_date(item["contentDetails"]["duration"]),
        "url": f"https://www.youtube.com/watch?v={video_id}",
        # "otherDeails": item
    }
    return video_details

    
def get_video_comments(video_id: str, max_results: int = 50):
    """
    Retrieve top-level comments for a specific video
    """
    yt_client = get_youtube_client()

    request = yt_client.commentThreads().list(
        part="snippet",
        videoId=video_id,
        maxResults=max_results,
        textFormat="plainText"
    )
    response = request.execute()

    comments = []
    for item in response.get("items", []):
        top_comment = item["snippet"]["topLevelComment"]["snippet"]
        comments.append({
            "authorDisplayName": top_comment["authorDisplayName"],
            "textDisplay": top_comment["textDisplay"],
            "likeCount": top_comment["likeCount"],
            "publishedAt": top_comment["publishedAt"],
        })
    return comments



def get_video_metrics(video_id: str):
    """
    Retrieve detailed analytics data such as engagement rate, like ratio, tags, etc.
    """
    yt_client = get_youtube_client()
    request = yt_client.videos().list(
        part="snippet,contentDetails,statistics",
        id=video_id
    )
    response = request.execute()

    if not response.get("items"):
        return {'error': 'Video not found'}

    item = response["items"][0]
    stats = item["statistics"]
    snippet = item["snippet"]

    view_count = int(stats.get("viewCount", 0))
    like_count = int(stats.get("likeCount", 0))
    comment_count = int(stats.get("commentCount", 0))
    engagement_rate = ((like_count + comment_count) / view_count) * 100 if view_count else 0

    metrics = {
        "categoryId": snippet.get("categoryId"),
        "tags": snippet.get("tags", []),
        "viewCount": view_count,
        "likeCount": like_count,
        "commentCount": comment_count,
        "engagementRate": round(engagement_rate, 2),
        "duration": humanize_date(item["contentDetails"]["duration"]),
    }
    return {"video_id": video_id, "metrics": metrics}



def get_video_transcript(video_id: str, language: str = "en"):
    """
    Retrieve the transcript for a specific YouTube video.
    """
    try:
        transcript_data = YouTubeTranscriptApi().fetch(video_id, languages=[language]).snippets
        transcript_text = " ".join([ snippet.text for snippet in transcript_data])
        return {"video_id": video_id, "transcript": transcript_text, "transcript_snippets": transcript_data}
    except TranscriptsDisabled:
        return {"error": "Transcripts are disabled for this video"}
    except NoTranscriptFound:
        return {"error": "No transcript found for this video"}
    except Exception as e:
        return {"error": str(e)}


def find_transcript_segments(
    query: str,
    video_id: str,
    language: str = "en"
):
    """
    Analyze transcript text and identify the most relevant timestamps to a query or lesson concept.
    """
    from helpers.openai import get_openai_client

    try:
        gpt_client = get_openai_client()

        # Fetch transcript
        transcript_data = YouTubeTranscriptApi().fetch(video_id, languages=[language]).snippets
        texts = [t["text"] for t in transcript_data]

        # Generate embeddings
        text_embeddings = gpt_client.embeddings.create(
            model="text-embedding-3-small",
            input=texts
        ).data
        query_embedding = gpt_client.embeddings.create(
            model="text-embedding-3-small",
            input=query
        ).data[0].embedding

        # Cosine similarity
        def cosine(a, b):
            return np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b))

        similarities = [
            (cosine(query_embedding, e.embedding), i)
            for i, e in enumerate(text_embeddings)
        ]

        # Sort and select top segments
        top_matches = sorted(similarities, reverse=True)[:5]
        results = []
        for score, idx in top_matches:
            t = transcript_data[idx]
            results.append({
                "text": t["text"],
                "start": t["start"],
                "duration": t["duration"],
                "score": round(score, 3)
            })

        return {
            "query": query,
            "video_id": video_id,
            "relevant_segments": results,
        }

    except Exception as e:
        return {"error": str(e)}



def compose_course_with_videos(course_outline: dict, search_depth: int = 5, language: str = "en"):
    """
    Compose a full course with YouTube resources attached to each lesson.
    """
    try:
        enriched_course = {
            "course_title": course_outline.get("title", "Untitled Course"),
            "chapters": []
        }

        for chapter in course_outline.get("chapters", []):
            chapter_entry = {"title": chapter.get("title"), "lessons": []}

            for lesson in chapter.get("lessons", []):
                topic = lesson.get("title") or lesson.get("name")

                # Step 1: Search for videos related to the topic
                search_results = get_youtube_videos(topic)
                candidate_videos = search_results[:search_depth]

                best_clip = None
                best_score = -1

                for video in candidate_videos:
                    video_id = video["videoId"]

                    # Step 2: Try to fetch transcript
                    transcript_result = get_video_transcript(video_id, language)
                    if "error" in transcript_result:
                        continue

                    # Step 3: Find relevant segments
                    segment_result = find_transcript_segments(topic, video_id, language)
                    if "error" in segment_result:
                        continue

                    # Pick top segment
                    top_segment = segment_result["relevant_segments"][0] if segment_result["relevant_segments"] else None
                    if not top_segment:
                        continue

                    score = top_segment["score"]
                    if score > best_score:
                        best_score = score
                        best_clip = {
                            "video_id": video_id,
                            "url": f"https://www.youtube.com/watch?v={video_id}",
                            "title": video["title"],
                            "start": top_segment["start"],
                            "duration": top_segment["duration"],
                            "snippet": top_segment["text"],
                            "score": score,
                        }

                lesson_entry = {
                    "title": topic,
                    "video": best_clip or {"note": "No relevant video found"}
                }

                chapter_entry["lessons"].append(lesson_entry)

            enriched_course["chapters"].append(chapter_entry)

        return enriched_course

    except Exception as e:
        return {"error": str(e)}




