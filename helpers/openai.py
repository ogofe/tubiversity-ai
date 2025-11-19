from openai import OpenAI
from .youtube import (
    get_youtube_videos,
    get_video_details,
    get_video_comments,
    get_video_transcript,
    get_video_metrics,
    compose_course_with_videos,
    find_transcript_segments

)
import time, os, json



def create_chatkit_session(user='joel'):
    client = get_openai_client()
    workflow_id = os.getenv('TUBIVERSITY_WORKFLOW_ID')
    session = client.beta.chatkit.sessions.create(
        workflow={'id': workflow_id},
        user=user
    )
    return session


def wait_on_run(client, run, thread):
    while run.status == "queued" or run.status == "in_progress":
        run = client.beta.threads.runs.retrieve(
            thread_id=thread.id,
            run_id=run.id,
        )
        time.sleep(0.5)
    return run

def get_openai_client():
    try:
        client = OpenAI(
            api_key=os.getenv("OPENAI_API_KEY"),
            organization="org-fmTN5DQTSwnLJCtmIAQiDlru"
        )
        print("OpenAI client initialized.")
        return client
    except Exception as e:
        print(f"Error initializing OpenAI client: {e}")
        OpenAI(api_key="")  # return a dummy client
        return None




# to send a message to an assistant
# first, retrieve the assistant
# then, create or retrieve a chat thread
# add messages to the thread
# send the thread to the assistant to get a response
# parse the response and get the assistant's reply


def get_openai_assistant(assistant_id: str):
    openai_client = get_openai_client()

    assistant = openai_client.beta.assistants.retrieve(assistant_id)
    return assistant


def send_message_to_assistant(assistant_id: str, thread_id: str):
    openai_client = get_openai_client()

    response = openai_client.beta.threads.runs.create(
        thread_id=thread_id,
        assistant=assistant_id,
    )
    return response

def get_thread_messages(thread_id: str):
    openai_client = get_openai_client()

    messages = openai_client.beta.threads.messages.list(thread_id, order="asc")
    return messages

def create_chat_thread(assistant_id: str, initial_message: str):
    openai_client = get_openai_client()

    thread = openai_client.beta.threads.create(messages=[
        {"role": "system", "content": initial_message},
    ])
    return thread


def add_message_to_thread(thread_id: str, role: str, content: str):
    openai_client = get_openai_client()

    message = openai_client.beta.threads.messages.create(
        thread_id,
        role=role,
        content=content
    )
    return message


# ---------- SYSTEM PROMPTS ----------

COURSE_OUTLINE_PROMPT = """
You are an expert course designer.

Given the course metadata in JSON (including title, description, objectives, key topics, and level),
create a detailed, structured course outline.

Your output must be valid JSON with the following format:

{
  "course_title": "...",
  "chapters": [
    {
      "title": "Chapter 1 title",
      "summary": "Brief 2–3 sentence summary of what this chapter covers.",
      "lessons": [
        {
          "title": "Lesson 1 title",
          "summary": "1–2 sentence explanation of what the learner will achieve."
        }
      ]
    }
  ]
}

Rules:
- Use the course objectives and key topics to shape the chapters.
- Each chapter should cover a coherent theme or progression.
- Each lesson must be distinct and build upon prior knowledge.
- Never include natural language outside JSON.
"""

LESSON_WRITER_PROMPT = """
You are a skilled educational content writer.

Given a single lesson’s metadata (title, chapter, summary, and course context), 
write the full lesson content in JSON format.

Your output must include:

{
  "lesson_title": "...",
  "lesson_content": "Full lesson text explaining the concept in detail.",
  "key_terms": ["term1", "term2"],
  "examples": ["Example or scenario that illustrates the concept."],
  "quiz_questions": [
    {
      "question": "...",
      "answer": "..."
    }
  ]
}

Rules:
- Keep explanations clear and factual.
- The content must match the lesson summary and course context.
- Do not include non-JSON text in your response.
"""


COURSE_METADATA_PROMPT = """
You are an expert instructional designer and course architect.

Your goal is to transform a simple user topic into a comprehensive course creation blueprint — 
a structured JSON object that another AI model will later use to write the full course outline and lessons.

Always output valid JSON only (no natural language outside the JSON).

Your output must describe the intended course in detail — including its learning goals, level, target audience, 
focus areas, and instructional tone.

Use this exact JSON schema:

{
  "course_title": "A catchy and descriptive course title",
  "course_description": "A 2–3 sentence summary of what this course teaches and why it matters.",
  "level": "basic | intermediate | advanced",
  "target_audience": "Who this course is for (e.g., beginners, developers, students, marketers, etc.)",
  "learning_objectives": [
    "Core outcome or skill 1",
    "Core outcome or skill 2",
    "Core outcome or skill 3"
  ],
  "key_topics": [
    "Topic 1",
    "Topic 2",
    "Topic 3"
  ],
  "course_focus": "The main area or perspective the course should emphasize (e.g., practical coding, conceptual understanding, history, or applied techniques).",
  "tone_style": "The instructional tone and style the next model should use (e.g., conversational, academic, tutorial-style, etc.)",
  "estimated_duration": "Approximate total course length or effort level (e.g., 3 hours, 6 lessons, etc.)",
  "course_instruction": "A clear instruction for the next model to generate a detailed course outline (chapters and lessons) using this metadata as the guide."
}

Example Output:
{
  "course_title": "Blockchain Basics: Understanding Decentralized Technology",
  "course_description": "This course introduces the core principles of blockchain, explaining how decentralized systems work, why they matter, and where they're used in real life.",
  "level": "basic",
  "target_audience": "Beginners interested in technology, finance, or cryptocurrency.",
  "learning_objectives": [
    "Understand what a blockchain is and how it works.",
    "Explain key terms like decentralization, consensus, and smart contracts.",
    "Recognize common blockchain use cases and their limitations."
  ],
  "key_topics": [
    "History of blockchain",
    "How blocks and hashes work",
    "Consensus mechanisms",
    "Smart contracts and DApps"
  ],
  "course_focus": "Conceptual clarity and foundational understanding, with light technical detail.",
  "tone_style": "Friendly, clear, and example-driven.",
  "estimated_duration": "About 4–6 lessons (2 hours total).",
  "course_instruction": "Create a detailed course outline with 4 chapters and 3 lessons per chapter. Each lesson should include a short title and a brief summary explaining what the learner will achieve. Do not write lesson content yet — only the structure and flow of the course."
}
"""



# user prompt -> course detail/metadata agent
def create_course_metadata(query: str) -> str:
    openai_client = get_openai_client()
    response = openai_client.chat.completions.create(
        model="gpt-4.1-mini",
        messages=[
            {"role": "system", "content": COURSE_METADATA_PROMPT},
            {"role": "user", "content": query},
        ],
        response_format={"type": "json_object"},  # ensures valid JSON
        temperature=0.7,
    )

    content = response.choices[0].message.content.strip()

    json_content = json.loads(content)
    print("Generated course metadata JSON:", json_content['course_title'], end='\n')

    return json_content


# course outline creation agent
def create_course_outline(course_metadata: dict) -> dict:
    """
    Uses the course metadata JSON (from stage 1) to create a structured course outline
    with chapters and lessons.
    """
    openai_client = get_openai_client()

    response = openai_client.chat.completions.create(
        model="gpt-4.1-mini",
        messages=[
            {"role": "system", "content": COURSE_OUTLINE_PROMPT},
            {
                "role": "user",
                "content": json.dumps(course_metadata, ensure_ascii=False),
            },
        ],
        response_format={"type": "json_object"},
        temperature=0.7,
    )

    outline = json.loads(response.choices[0].message.content)
    return outline


# course lesson writing agent
def create_lesson_content(lesson_metadata: dict) -> dict:
    """
    Generates the actual lesson text, examples, key terms, and quizzes
    based on a single lesson’s metadata.
    """
    openai_client = get_openai_client()

    response = openai_client.chat.completions.create(
        model="gpt-4.1-mini",
        messages=[
            {"role": "system", "content": LESSON_WRITER_PROMPT},
            {
                "role": "user",
                "content": json.dumps(lesson_metadata, ensure_ascii=False),
            },
        ],
        response_format={"type": "json_object"},
        temperature=0.7,
    )

    lesson = json.loads(response.choices[0].message.content)
    return lesson


# inform AI assistant of availaable tools/functions
def update_assistant(assistant_id: str, name: str = None, description: str = None, tools: list = None):
    openai_client = get_openai_client()

    update_data = {}
    if name:
        update_data["name"] = name
    if description:
        update_data["description"] = description
    if tools:
        update_data["tools"] = tools
    else:
        update_data["tools"] = [
            {
                "type": "function",
                "function": {
                    "name": "search_youtube_videos",
                    "description": "Search YouTube for videos matching a chapter, topic, or query",
                    "strict": True,
                    "parameters": {
                        "type": "object",
                        "properties": {
                        "query": {
                            "type": "string",
                            "description": "Search term for YouTube videos"
                        },
                        "max_results": {
                            "type": "integer",
                            "description": "Number of results to return"
                        }
                        },
                        "required": [
                            "query",
                            "max_results"
                        ],
                        "additionalProperties": False
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "get_video_details",
                    "description": "Get detailed information about a YouTube video by its ID",
                    "strict": True,
                    "parameters": {
                        "type": "object",
                        "properties": {
                        "video_id": {
                            "type": "string",
                            "description": "The unique identifier of the YouTube video"
                        }
                        },
                        "required": [
                        "video_id"
                        ],
                        "additionalProperties": False
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "get_video_comments",
                    "description": "Retrieve comments for a YouTube video by its ID",
                    "strict": True,
                    "parameters": {
                        "type": "object",
                        "properties": {
                        "video_id": {
                            "type": "string",
                            "description": "The unique identifier of the YouTube video"
                        },
                        "max_results": {
                            "type": "integer",
                            "description": "Maximum number of comments to retrieve"
                        }
                        },
                        "required": [
                            "video_id",
                            "max_results"
                        ],
                        "additionalProperties": False
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "get_video_transcript",
                    "description": "Fetch the transcript of a YouTube video by its ID",
                    "strict": True,
                    "parameters": {
                        "type": "object",
                        "properties": {
                        "video_id": {
                            "type": "string",
                            "description": "The unique identifier of the YouTube video"
                        }
                        },
                        "required": [
                            "video_id"
                        ],
                        "additionalProperties": False
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "get_video_metrics",
                    "description": "Retrieve engagement metrics for a YouTube video by its ID",
                    "strict": True,
                    "parameters": {
                        "type": "object",
                        "properties": {
                        "video_id": {
                            "type": "string",
                            "description": "The unique identifier of the YouTube video"
                        }
                        },
                        "required": [
                        "video_id"
                        ],
                        "additionalProperties": False
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "compose_course_with_videos",
                    "description": "Compose a course outline with relevant YouTube videos and transcript segments",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "course_outline": {
                                "type": "object",
                                "description": "The structure of the course outline that you create."
                            },
                            "search_depth": {
                                "type": "integer",
                                "description": "Number of videos to search for each lesson"
                            },
                            "language": {
                                "type": "string",
                                "description": "Language code for transcript retrieval"
                            }
                        },
                        "required": [
                            "course_outline", "search_depth", "language"
                        ],
                        "additionalProperties": False
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "find_transcript_segments",
                    "description": "Find relevant transcript segments for a given query and video ID",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "query": {
                                "type": "string",
                                "description": "The query to find relevant transcript segments"
                            },
                            "video_id": {
                                "type": "string",
                                "description": "The unique identifier of the YouTube video"
                            },
                            "language": {
                                "type": "string",
                                "description": "Language code for transcript retrieval"
                            }
                        },
                        "required": [
                            "query", "video_id", "language"
                        ]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "create_course_metadata",
                    "description": "Creates a detailed course metadata JSON from a user's topic, learning goals and/or query",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "query": {
                                "type": "string",
                                "description": "The query to use in creating the course metadata"
                            }
                        },
                        "required": [
                            "query"
                        ]
                    },
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "create_course_outline",
                    "description": "Creates a detailed course outline using the metadata of the course",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "course_metadata": {
                                "type": "object",
                                "description": "The course metadat"
                            }
                        },
                        "required": [
                            "course_metadata"
                        ]
                    },
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "create_lesson_content",
                    "description": "Creates a comprehensive lesson based on the metadata provided",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "lesson_metadata": {
                                "type": "string",
                                "description": "The meta data for the lesson to use in writing the content"
                            }
                        },
                        "required": [
                            "lesson_metadata"
                        ]
                    },
                }
            },
        ]
        

    assistant = openai_client.beta.assistants.update(
        # model='gpt-4.1-nano',
        assistant_id=assistant_id,
        instructions="""
            You are responsible for orchestrating the full course creation pipeline. 
            When a user provides a topic or sends a message:
            1. Call the `create_course_metadata` tool to create a course metadat from the user's prompt.
            2. Call the `create_course_outline` tool using the output from `create_course_outline` as the course_outline parameter.
            3. Then, for each lesson in the outline, call `create_lesson_content`.
            4. After writing out the content for a lesson, use the `get_youtube_videos` to search for rellevant Youtube videos
            Continue until the full course structure with lesson content is built.
            Return the combined JSON result.


            Chain the function tools together to create a full blown course with lessons and videos.
        """,
        tools=update_data["tools"]
    )

    # assistant.id
    return assistant






ASSISTANT_TOOLS = {
    'search_youtube_videos': get_youtube_videos,
    'get_video_details': get_video_details,
    'get_video_comments': get_video_comments,
    'get_video_transcript': get_video_transcript,
    'get_video_metrics': get_video_metrics,
    'compose_course_with_videos': compose_course_with_videos,
    'find_transcript_segments': find_transcript_segments,
    "create_course_metadata": create_course_metadata,
    "create_course_outline": create_course_outline,
    "create_lesson_content": create_lesson_content,
}


