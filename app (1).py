"""Website for the Haveli Restaurant AI Agent."""
import gradio as gr

from agent import FAQ, INFO, MENU, HaveliAgent

sessions = {}  # one agent per website visitor, so orders do not mix


def respond(message, history, request: gr.Request):
    sid = request.session_hash
    if not history or sid not in sessions:
        try:
            sessions[sid] = HaveliAgent()
        except RuntimeError as error:
            return f"Setup error: {error}"
    return sessions[sid].reply(message)


def menu_markdown():
    text = ""
    for category, dishes in MENU.items():
        text += f"### {category}\n| Dish | Price |\n|---|---:|\n"
        text += "".join(f"| {d} | Rs. {p:,} |\n" for d, p in dishes.items()) + "\n"
    return text


with gr.Blocks(title=INFO["name"]) as website:
    gr.Markdown(
        f"# 🏰 {INFO['name']}\n"
        f"Authentic Pakistani food · Open 24 Hours"
    )
    with gr.Tab("💬 Chat with our Agent"):
        gr.ChatInterface(
            respond,
            examples=["Show me the menu", "I want 2 Chicken Biryani and 1 Lassi",
                      "Book a table for 4 tomorrow at 8 pm", "I have a complaint"],
        )
    with gr.Tab("🍽️ Menu"):
        gr.Markdown(menu_markdown())
    with gr.Tab("📍 About"):
        gr.Markdown(
            f"**Address:** {INFO['address']}\n\n**Phone:** {INFO['phone']}\n\n"
            + "\n".join(f"- {line}" for line in FAQ)
        )

if __name__ == "__main__":
    website.launch(share=True)
