# create_embeddings.py

import json
from openai import OpenAI
import chromadb
from config import (
    OPENAI_API_KEY, 
    EMBEDDING_MODEL, 
    CHROMA_DB_PATH, 
    COLLECTION_NAME
)

def load_processed_data():
    """Load the processed data from JSON"""
    print("📂 Loading processed data...")
    
    with open("./data/processed_data.json", "r", encoding="utf-8") as f:
        data = json.load(f)
    
    print(f"✅ Loaded {len(data['projects'])} projects")
    return data

def chunk_company_info(company_text):
    """Split company info by actual headings"""
    print("\n📄 Chunking company info by headings...")
    
    # Define actual headings from your PDF
    headings = [
        "About Tafsol Technologies",
        "Our Global Presence",
        "Our Leadership Team",
        "Our Services",
        "Our Track Record",
        "Industry Recognition & Partnerships",
        "Our Solutions Portfolio",
        "Why Choose Tafsol Technologies?"
    ]
    
    chunks = []
    
    for i, heading in enumerate(headings):
        # Find where this heading starts
        start_idx = company_text.find(heading)
        
        if start_idx == -1:
            continue
        
        # Find where next heading starts (or end of text)
        if i + 1 < len(headings):
            next_heading = headings[i + 1]
            end_idx = company_text.find(next_heading, start_idx + len(heading))
            if end_idx == -1:
                end_idx = len(company_text)
        else:
            end_idx = len(company_text)
        
        # Extract content
        content = company_text[start_idx:end_idx].strip()
        
        # Only add if has substantial content
        if len(content) > 100:
            chunks.append({
                "heading": heading,
                "text": content,
                "type": "company_info"
            })
    
    print(f"✅ Created {len(chunks)} company info chunks")
    for chunk in chunks:
        print(f"   - {chunk['heading']}")
    
    return chunks

def create_embeddings(company_chunks, projects):
    """Generate embeddings and store in ChromaDB"""
    print("\n🧠 Creating embeddings and storing in ChromaDB...")
    
    # Initialize OpenAI
    client = OpenAI(api_key=OPENAI_API_KEY)
    
    # Initialize ChromaDB
    chroma_client = chromadb.PersistentClient(path=CHROMA_DB_PATH)
    
    # Delete old collection if exists
    try:
        chroma_client.delete_collection(name=COLLECTION_NAME)
        print("🗑️  Deleted old collection")
    except:
        pass
    
    # Create new collection
    collection = chroma_client.create_collection(name=COLLECTION_NAME)
    print(f"✅ Created collection: {COLLECTION_NAME}")
    
    # === Embed Company Info ===
    print(f"\n📊 Processing company info chunks...")
    for i, chunk in enumerate(company_chunks, 1):
        print(f"  {i}/{len(company_chunks)}: {chunk['heading']}")
        
        # Generate embedding
        response = client.embeddings.create(
            model=EMBEDDING_MODEL,
            input=chunk['text']
        )
        embedding = response.data[0].embedding
        
        # Store in ChromaDB
        collection.add(
            embeddings=[embedding],
            documents=[chunk['text']],
            metadatas=[{
                "type": "company_info",
                "heading": chunk['heading']
            }],
            ids=[f"company_{i}"]
        )
    
    # === Embed Projects ===
    print(f"\n📊 Processing projects...")
    for i, project in enumerate(projects, 1):
        print(f"  {i}/{len(projects)}: {project['name']}")
        
        # Generate embedding
        response = client.embeddings.create(
            model=EMBEDDING_MODEL,
            input=project['search_text']
        )
        embedding = response.data[0].embedding
        
        # Store in ChromaDB
        collection.add(
            embeddings=[embedding],
            documents=[project['search_text']],
            metadatas=[{
                "type": "project",
                "id": project['id'],
                "name": project['name'],
                "techstack": project['techstack'],
                "platform_type": project['platform_type']
            }],
            ids=[f"project_{project['id']}"]
        )
    
    print(f"\n✅ Successfully created embeddings!")
    print(f"   Company info: {len(company_chunks)} chunks")
    print(f"   Projects: {len(projects)} projects")
    print(f"📦 Stored in: {CHROMA_DB_PATH}")

def main():
    print("\n🚀 Starting Embedding Creation...\n")
    
    # Load data
    data = load_processed_data()
    
    # Chunk company info
    company_chunks = chunk_company_info(data['company_info'])
    
    # Create embeddings
    create_embeddings(company_chunks, data['projects'])
    
    print("\n✅ Embedding creation complete!\n")

if __name__ == "__main__":
    main()