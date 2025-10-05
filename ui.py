import gradio as gr
import requests
import json
import time
import os
from datetime import datetime

BASE_URL = os.getenv("BASE_URL", "http://localhost:8001")

class EmailRAGChatbotUI:
    def __init__(self):
        self.session_id = None
        self.current_thread = None
        self.threads = []

    def load_threads(self):
        for attempt in range(2):
            try:
                resp = requests.get(f"{BASE_URL}/threads")
                resp.raise_for_status()
                data = resp.json()
                self.threads = data['threads']
                return [f"{t['thread_id']} - {t['subject'][:50]}" for t in self.threads]
            except Exception as e:
                print(f"Error loading threads (attempt {attempt+1}): {e}")
                time.sleep(2)
        return []

    def start_session(self, thread_selection):
        if not thread_selection:
            return "Please select a thread first", "", ""

        if isinstance(thread_selection, list):
            thread_selection = thread_selection[0]
        thread_id = thread_selection.split(" - ")[0]

        for attempt in range(2):
            try:
                resp = requests.post(
                    f"{BASE_URL}/start_session",
                    json={"thread_id": thread_id}
                )
                resp.raise_for_status()
                data = resp.json()
                self.session_id = data['session_id']
                self.current_thread = thread_id

                return (
                    f"Session started for thread: {thread_id}",
                    f"Session ID: {self.session_id}\nThread: {thread_id}",
                    ""
                )
            except Exception as e:
                print(f"Error starting session (attempt {attempt+1}): {e}")
                time.sleep(2)
        return f"Failed to start session for thread {thread_id}", "", f"Error starting session after retries"

    def ask_question(self, question, search_outside, chat_history):
        if not self.session_id:
            return chat_history, "", "Please start a session first"

        if not question.strip():
            return chat_history, "", "Please enter a question"

        for attempt in range(2):
            try:
                url = f"{BASE_URL}/ask"
                if search_outside:
                    url += "?search_outside_thread=true"

                resp = requests.post(
                    url,
                    json={"session_id": self.session_id, "text": question}
                )
                resp.raise_for_status()
                data = resp.json()

                chat_history.append((question, data['answer']))

                debug_info = f"**Query Rewrite:**\n{data['rewrite']}\n\n**Retrieved Documents (top-5):**\n"
                for i, doc in enumerate(data['retrieved'][:5], 1):
                    debug_info += f"{i}. ID: {doc['idx']}, Type: {doc['type']}, Score: {doc['score']:.3f}\n"
                    debug_info += f"   Preview: {doc['preview']}\n"
                debug_info += "\n**Citations Used:**\n"
                for cit in data['citations']:
                    debug_info += f"- {json.dumps(cit, indent=2)}\n"
                debug_info += f"\n**Trace ID:** {data['trace_id']}"

                return chat_history, "", debug_info

            except Exception as e:
                print(f"Error asking question (attempt {attempt+1}): {e}")
                time.sleep(2)
        return chat_history, question, "Error asking question after retries"

    def reset_session(self):
        if not self.session_id:
            return "No active session", "", ""

        for attempt in range(2):
            try:
                resp = requests.post(
                    f"{BASE_URL}/reset_session",
                    json={"session_id": self.session_id}
                )
                resp.raise_for_status()
                self.session_id = None
                self.current_thread = None
                return "Session reset", "", "Memory cleared"
            except Exception as e:
                print(f"Error resetting session (attempt {attempt+1}): {e}")
                time.sleep(2)
        return "Error resetting session after retries", "", ""

def create_ui():
    ui = EmailRAGChatbotUI()

    with gr.Blocks(title="Email + Attachment RAG Chatbot") as app:
        gr.Markdown("# Email + Attachment RAG Chatbot")
        gr.Markdown("Ask questions about email threads with grounded citations")

        with gr.Row():
            with gr.Column(scale=2):
                thread_dropdown = gr.Dropdown(
                    label="Select Thread",
                    choices=[],
                    value=None,
                    interactive=True,
                    allow_custom_value=False
                )
                start_btn = gr.Button("Start Session", variant="primary")
                session_status = gr.Textbox(label="Status", lines=1)

                chatbot = gr.Chatbot(label="Conversation", height=400, type="messages")

                with gr.Row():
                    question_input = gr.Textbox(
                        label="Your Question",
                        placeholder="Type your question here...",
                        lines=2,
                        scale=4
                    )
                    search_outside = gr.Checkbox(
                        label="Search outside thread",
                        value=False,
                        scale=1
                    )

                with gr.Row():
                    send_btn = gr.Button("Send", variant="primary")
                    reset_btn = gr.Button("Reset Session")

            with gr.Column(scale=1):
                gr.Markdown("### Debug Panel")
                session_info = gr.Textbox(
                    label="Session Info",
                    lines=3,
                    interactive=False
                )
                debug_output = gr.Markdown(
                    label="Debug Information",
                    value="*Query rewrite, retrieved docs, and citations will appear here*"
                )

        def update_thread_choices():
            choices = ui.load_threads()
            return gr.update(choices=choices, value=None)

        thread_dropdown.change(fn=update_thread_choices, inputs=[], outputs=thread_dropdown)
        update_thread_choices()

        start_btn.click(
            ui.start_session,
            inputs=[thread_dropdown],
            outputs=[session_status, session_info, debug_output]
        )

        send_btn.click(
            ui.ask_question,
            inputs=[question_input, search_outside, chatbot],
            outputs=[chatbot, question_input, debug_output]
        )

        question_input.submit(
            ui.ask_question,
            inputs=[question_input, search_outside, chatbot],
            outputs=[chatbot, question_input, debug_output]
        )

        reset_btn.click(
            ui.reset_session,
            outputs=[session_status, session_info, debug_output]
        )

    return app

if __name__ == "__main__":
    app = create_ui()
    app.launch(server_name="0.0.0.0", server_port=7870, share=False)
