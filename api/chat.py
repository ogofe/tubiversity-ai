# api/chat.py
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from helpers.openai import (
    get_openai_client,
    ASSISTANT_TOOLS,
    update_assistant,
)
from openai.types.beta.assistant_stream_event import ThreadRunRequiresAction
import os
import asyncio
import json

router = APIRouter()
ASSISTANT_ID = os.getenv("OPENAI_ASSISTANT_ID", "asst_3wzrzCta5WAqqJzw49gSiiC4")

def make_message(role, message_type, content):
    return json.dumps({
        "type": "message",
        "role": role,
        "message_type": message_type,
        "content": content
    })


@router.websocket("/ai/chat/")
async def chat_websocket(websocket: WebSocket):
    await websocket.accept()
    client = get_openai_client()
    thread = client.beta.threads.create()

    try:
        update_assistant(ASSISTANT_ID)
        while True:
            user_message = await websocket.receive_text()

            client.beta.threads.messages.create(
                thread_id=thread.id,
                role="user",
                content=user_message,
            )

            
            with client.beta.threads.runs.create_and_stream(
                thread_id=thread.id,
                assistant_id="asst_3wzrzCta5WAqqJzw49gSiiC4",
            ) as stream:
                pending_tool_calls = {}

                # Called when a run step (e.g., tool or reasoning step) is created
                def handle_run_step_created(run_step):
                    print(f"Run step created: {run_step.id}, type: {run_step.step_details}")

                # Called whenever a tool call is created
                def handle_tool_call_created(tool_call):
                    print(f"Tool call created: {tool_call}")
                    pending_tool_calls.update(tool_call)
                

                # Called when a tool call finishes
                def handle_tool_call_done(tool_call):
                    try:
                        fn_name = tool_call.function.name
                        args = tool_call.function.arguments or "{}"
                        parsed_args = json.loads(args)
                        print(f"Executing tool {fn_name} with args: {parsed_args} \n")

                        if fn_name in ASSISTANT_TOOLS:
                            result = ASSISTANT_TOOLS[fn_name](**parsed_args)

                            expected_calls = getattr(
                                stream.current_run.required_action.submit_tool_outputs, "tool_calls", []
                            )

                            print("Sending message to stream...\n")

                            message = {
                                "role": "ai",
                                "type": "tool_result",
                                "tool_name": fn_name,
                                "args": parsed_args,
                                "result": result
                            }
                            
                            asyncio.create_task(
                                websocket.send_text(json.dumps(message))
                            )

                            new_stream = client.beta.threads.runs.submit_tool_outputs_stream(
                                thread_id=thread.id,
                                run_id=stream.current_run.id,
                                tool_outputs=[
                                    {'tool_call_id': tool_call.id, "output": json.dumps(result)}
                                ]
                                # tool_outputs= [
                                #     {"tool_call_id": k, "output": v}
                                #     for k, v in pending_tool_calls.items()
                                # ]
                            )

                            # new_stream.



                            print("Expected Tools:", expected_calls)
                            
                            if len(pending_tool_calls) == len(expected_calls):
                                pending_tool_calls.clear()
                                print("All tool outputs submitted.")
                        
                    except Exception as e:
                        print(f"Tool error: {e}")


                # Stream text tokens live
                def handle_text_delta(delta, snapshot):
                    print("Message Strarted:", delta.content[0])
                    if delta and delta.content:
                        block = delta.content[0]
                        print("block type:", block.type)
                        if block.type == "text":
                            # asyncio.create_task(websocket.send_text(block.text.value))
                            try:
                                structured = json.loads(block.text.value)
                                asyncio.create_task(websocket.send_text(make_message("ai", "course_outline", structured)))
                            except Exception:
                                asyncio.create_task(websocket.send_text(make_message("ai", "text", block.text.value or "")))
                        else:
                            print("Another block type:", block.type)

                # Log when text completes
                def handle_text_done(text):
                    print(f"Text done received: {text.value}")
                    try:
                        structured = json.loads(text.value)
                        asyncio.create_task(websocket.send_text(make_message("ai", "course_outline", structured)))
                    except Exception:
                        asyncio.create_task(websocket.send_text(make_message("ai", "text", text.value or "")))


                # Clean end of response
                def handle_end():
                    asyncio.create_task(websocket.send_text(make_message("ai", "end", "[[END]]")))

                # Register event callbacks
                stream.on_message_delta = handle_text_delta
                stream.on_text_done = handle_text_done
                stream.on_run_step_created = lambda event: print(f"Tool call created: {event}")
                stream.on_end = handle_end
                # Register structured callbacks
                stream.on_run_step_created = handle_run_step_created
                stream.on_tool_call_created = handle_tool_call_created
                # stream.on_tool_call_delta = handle_tool_call_delta
                stream.on_tool_call_done = handle_tool_call_done


                # Block until done
                stream.until_done()

    except WebSocketDisconnect:
        print("WebSocket disconnected by client.")
        return

    except Exception as e:
        try:
            # await websocket.send_text(f"[[ERROR]] {str(e)}")
            await websocket.send_text(make_message("system", "error", str(e)))
        except RuntimeError:
            pass
        print(f"WebSocket error: {e}")

    finally:
        try:
            await websocket.close()
        except RuntimeError:
            pass
