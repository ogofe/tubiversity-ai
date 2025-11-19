# mcp_server.py
from fastmcp import FastMCP
from helpers.openai import (
    get_openai_client,
    create_course_metadata,
    create_course_outline,
    create_lesson_content,
)
from helpers.youtube import (
    get_youtube_videos,
    get_video_details,
    get_video_comments,
    get_video_transcript,
    get_video_metrics,
)
from youtube_transcript_api import YouTubeTranscriptApi, TranscriptsDisabled, NoTranscriptFound
import numpy as np
import os, json

# Initialize MCP and OpenAI client
mcp = FastMCP("Tubiversity MCP Server")


# ============================================================
# YOUTUBE TOOLS
# ============================================================

@mcp.tool(
    name="search_youtube_videos",
    description="Search YouTube for videos that match a learning topic or concept query.",
)
def search_youtube_videos(query: str):
    """
    Returns a list of YouTube videos matching the provided query.
    Each video object contains title, URL, channel, and publish date.
    """
    try:
        return get_youtube_videos(query)
    except Exception as e:
        return {"error": str(e)}


@mcp.tool(
    name="get_video_details",
    description="Retrieve metadata for a YouTube video such as title, description, channel, and stats.",
)
def get_video_details_tool(video_id: str):
    try:
        return get_video_details(video_id)
    except Exception as e:
        return {"error": str(e)}


@mcp.tool(
    name="get_video_comments",
    description="Retrieve top-level comments for a YouTube video, useful for gauging audience feedback or sentiment.",
)
def get_video_comments_tool(video_id: str, max_results: int = 50):
    try:
        return get_video_comments(video_id, max_results)
    except Exception as e:
        return {"error": str(e)}


@mcp.tool(
    name="get_video_transcript",
    description="Fetch the transcript for a YouTube video, which can be used to locate and extract relevant sections for lessons.",
)
def get_video_transcript_tool(video_id: str, language: str = "en"):
    try:
        return get_video_transcript(video_id, language)
    except (TranscriptsDisabled, NoTranscriptFound) as e:
        return {"error": str(e)}
    except Exception as e:
        return {"error": str(e)}


@mcp.tool(
    name="get_video_metrics",
    description="Retrieve engagement metrics (views, likes, comments, engagement rate) for a video.",
)
def get_video_metrics_tool(video_id: str):
    try:
        return get_video_metrics(video_id)
    except Exception as e:
        return {"error": str(e)}


@mcp.tool(
    name="create_course_metadata",
    description="Create a course metadat from a user's query to be used \
        by an AI ti create a course outline.",
)
def create_course_metadata_tool(query: str):
    try:
        return create_course_metadata(query)
    except Exception as e:
        return {"error": str(e)}


@mcp.tool(
    name="create_course_outline",
    description="Use a course_metadata object to build a course outline",
)
def create_course_outline_tool(output_parsed: str):
    try:
        return create_course_outline(course_metadata=json.dumps(output_parsed))
    except Exception as e:
        return {"error": str(e)}


@mcp.tool(
    name="create_lesson_content",
    description="Write the lesson content for particular lesson.",
)
def create_course_lesson_content_tool(lesson_metadata: dict):
    try:
        return create_lesson_content(lesson_metadata)
    except Exception as e:
        return {"error": str(e)}

# ============================================================
# TRANSCRIPT ANALYSIS TOOL
# ============================================================

@mcp.tool(
    name="find_transcript_segments",
    description=(
        "Given a transcript and a learning topic or query, find the most relevant parts "
        "of the video. Returns start times, durations, and relevance scores."
    ),
)
def find_transcript_segments(
    query: str,
    video_id: str,
    language: str = "en"
):
    """
    Analyze transcript text and identify the most relevant timestamps to a query or lesson concept.
    """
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


# ============================================================
# COURSE COMPOSER TOOL
# ============================================================

@mcp.tool(
    name="compose_course_with_videos",
    description=(
        "Given a course outline (title, chapters, and lessons), "
        "find the most relevant YouTube videos and transcript segments "
        "for each lesson, creating a structured, enriched course."
    ),
)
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


# ============================================================
# Export MCP App
# ============================================================

mcp_app = mcp.http_app(path="/mcp", transport="streamable-http")
