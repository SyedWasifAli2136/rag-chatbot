# chatbot.py

from openai import OpenAI
import chromadb
from config import (
    OPENAI_API_KEY,
    OPENAI_MODEL,
    EMBEDDING_MODEL,
    CHROMA_DB_PATH,
    COLLECTION_NAME,
    SYSTEM_PROMPT,
    CLASSIFICATION_PROMPT,
    TOP_K_RESULTS,
    MAX_CONTEXT_MESSAGES,
    WHISPER_MODEL,
    TTS_VOICE
)
import json

class TafsolChatbot:
    """Main chatbot class"""
    
    def __init__(self):
        """Initialize chatbot"""
        print("🤖 Initializing Tafsol Chatbot...")
        
        # Initialize OpenAI
        self.client = OpenAI(api_key=OPENAI_API_KEY)
        
        # Initialize ChromaDB
        chroma_client = chromadb.PersistentClient(path=CHROMA_DB_PATH)
        self.collection = chroma_client.get_collection(name=COLLECTION_NAME)
        
        # Conversation memory
        self.conversation_history = []
        
        print("✅ Chatbot ready!\n")
    
    def classify_query(self, query):
        """Check if query is about Tafsol/projects using GPT intelligence"""
        
        # Use the classification prompt from config
        prompt = CLASSIFICATION_PROMPT.format(query=query)
        
        response = self.client.chat.completions.create(
            model=OPENAI_MODEL,
            messages=[{"role": "user", "content": prompt}],
            temperature=0,
            max_tokens=150
        )
        
        classification = response.choices[0].message.content.strip().upper()
        return "VALID" in classification
    
    def search_knowledge(self, query):
        """Search ChromaDB for relevant context"""
        
        # Generate query embedding
        response = self.client.embeddings.create(
            model=EMBEDDING_MODEL,
            input=query
        )
        query_embedding = response.data[0].embedding
        
        # Search in ChromaDB
        results = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=TOP_K_RESULTS
        )
        
        # Load full project data to get URLs
        with open("./data/processed_data.json", "r", encoding="utf-8") as f:
            data = json.load(f)
        
        # Format results
        context_parts = []
        
        for i in range(len(results['documents'][0])):
            doc = results['documents'][0][i]
            metadata = results['metadatas'][0][i]
            
            if metadata['type'] == 'company_info':
                context_parts.append(f"**{metadata['heading']}:**\n{doc}\n")
            else:  # project
                # Find full project details including URL
                project_id = metadata['id']
                project_full = next((p for p in data['projects'] if p['id'] == project_id), None)
                
                if project_full and project_full.get('url'):
                    context_parts.append(f"**Project: {metadata['name']}**\nTech Stack: {metadata['techstack']}\nType: {metadata['platform_type']}\nDescription: {doc}\nURL: {project_full['url']}\n")
                else:
                    context_parts.append(f"**Project: {metadata['name']}**\nTech Stack: {metadata['techstack']}\nType: {metadata['platform_type']}\nDescription: {doc}\n")
        
        return "\n---\n".join(context_parts)
    
    def chat(self, user_message):
        """Main chat function with enhanced behavior"""
        
        # Step 1: Classify query using GPT
        is_valid = self.classify_query(user_message)
        
        # Step 2: Handle off-topic naturally (let GPT craft response)
        if not is_valid:
            messages = [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": f"""A user asked an off-topic question: "{user_message}"

    This question is not related to Tafsol Technologies. Please:
    1. Acknowledge their question naturally
    2. Politely explain you specialize in Tafsol-related topics
    3. Offer to help with what you can assist with
    4. Be friendly and conversational, not robotic

    Respond naturally:"""}
            ]
            
            response = self.client.chat.completions.create(
                model=OPENAI_MODEL,
                messages=messages,
                temperature=0.8,
                max_tokens=100
            )
            
            return response.choices[0].message.content
        
        # Step 3: Search for relevant context
        context = self.search_knowledge(user_message)
        
        # Step 4: Build messages with context and conversation history
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT}
        ]
        
        # Add conversation history for memory
        messages.extend(self.conversation_history[-MAX_CONTEXT_MESSAGES:])
        
        # Add current query with context
        user_prompt = f"""Context from our knowledge base:

    {context}

    ---

    User Question: {user_message}

    Remember: 
    - Use the context as your source of truth
    - Enhance with helpful explanations
    - If the question is ambiguous, ask for clarification
    - Reference our conversation history naturally if relevant
    - Be conversational and genuinely helpful"""
        
        messages.append({"role": "user", "content": user_prompt})
        
        # Step 5: Get response from GPT
        response = self.client.chat.completions.create(
            model=OPENAI_MODEL,
            messages=messages,
            temperature=0.7,
            max_tokens=150
        )
        
        bot_response = response.choices[0].message.content
        
        # Step 6: Update conversation history for memory
        self.conversation_history.append({"role": "user", "content": user_message})
        self.conversation_history.append({"role": "assistant", "content": bot_response})
        
        return bot_response
    
    def chat_stream(self, user_message):
        """STREAMING chat function - yields tokens in real-time"""
        
        is_valid = self.classify_query(user_message)
        
        if not is_valid:
            messages = [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": f"""A user asked an off-topic question: "{user_message}"

    This question is not related to Tafsol Technologies. Please:
    1. Acknowledge their question naturally
    2. Politely explain you specialize in Tafsol-related topics
    3. Offer to help with what you can assist with
    4. Be friendly and conversational, not robotic

    Respond naturally:"""}
            ]
            
            stream = self.client.chat.completions.create(
                model=OPENAI_MODEL,
                messages=messages,
                temperature=0.8,
                max_tokens=100,
                stream=True
            )
            
            full_response = ""
            for chunk in stream:
                if chunk.choices[0].delta.content:
                    content = chunk.choices[0].delta.content
                    full_response += content
                    yield content
            
            self.conversation_history.append({"role": "user", "content": user_message})
            self.conversation_history.append({"role": "assistant", "content": full_response})
            return
        
        context = self.search_knowledge(user_message)
        
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT}
        ]
        
        messages.extend(self.conversation_history[-MAX_CONTEXT_MESSAGES:])
        
        user_prompt = f"""Context from our knowledge base:

    {context}

    ---

    User Question: {user_message}

    Remember: 
    - Use the context as your source of truth
    - Enhance with helpful explanations
    - If the question is ambiguous, ask for clarification
    - Reference our conversation history naturally if relevant
    - Be conversational and genuinely helpful"""
        
        messages.append({"role": "user", "content": user_prompt})
        
        stream = self.client.chat.completions.create(
            model=OPENAI_MODEL,
            messages=messages,
            temperature=0.7,
            max_tokens=150,
            stream=True
        )
        
        full_response = ""
        for chunk in stream:
            if chunk.choices[0].delta.content:
                content = chunk.choices[0].delta.content
                full_response += content
                yield content
        
        self.conversation_history.append({"role": "user", "content": user_message})
        self.conversation_history.append({"role": "assistant", "content": full_response})
        
    def voice_to_text(self, audio_file_path):
        """Convert voice to text using Whisper"""
        
        with open(audio_file_path, "rb") as audio_file:
            transcript = self.client.audio.transcriptions.create(
                model=WHISPER_MODEL,
                file=audio_file
            )
        
        return transcript.text
    
    def text_to_voice(self, text, output_path="response.mp3"):
        """Convert text to voice using TTS"""
        
        response = self.client.audio.speech.create(
            model="tts-1",
            voice=TTS_VOICE,
            input=text
        )
        
        response.stream_to_file(output_path)
        return output_path
    
    def reset_conversation(self):
        """Clear conversation history"""
        self.conversation_history = []
        print("🔄 Conversation reset")


# ===== Test the chatbot =====
def main():
    """Test chatbot in terminal"""
    
    chatbot = TafsolChatbot()
    
    print("=" * 60)
    print("🤖 TAFSOL AI CHATBOT - Test Mode")
    print("=" * 60)
    print("Commands:")
    print("  - Type your question and press Enter")
    print("  - Type 'reset' to clear conversation history")
    print("  - Type 'exit' to quit")
    print("=" * 60)
    print()
    
    while True:
        user_input = input("You: ").strip()
        
        if not user_input:
            continue
        
        if user_input.lower() == 'exit':
            print("\n👋 Goodbye!")
            break
        
        if user_input.lower() == 'reset':
            chatbot.reset_conversation()
            continue
        
        # Get response
        print("\n🤖 Bot: ", end="", flush=True)
        response = chatbot.chat(user_input)
        print(response)
        print("\n" + "-" * 60 + "\n")


if __name__ == "__main__":
    main()