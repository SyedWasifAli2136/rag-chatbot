# prepare_data.py

import pandas as pd
import json
import pymupdf  # For reading PDF
from config import COMPANY_INFO_PDF, PROJECTS_EXCEL

def read_company_info():
    """Read company information from PDF"""
    print("📖 Reading company info from PDF...")
    
    doc = pymupdf.open(COMPANY_INFO_PDF)
    company_text = ""
    
    for page in doc:
        company_text += page.get_text()
    
    doc.close()
    print(f"✅ Loaded company info: {len(company_text)} characters")
    return company_text

def read_projects():
    """Read projects from Excel"""
    print("📊 Reading projects from Excel...")
    
    # FIX 1: Skip first row, use row 2 as header
    df = pd.read_excel(PROJECTS_EXCEL)
    
    # Clean column names
    df.columns = df.columns.str.strip()
    
    print(f"Found columns: {df.columns.tolist()}")
    
    projects = []
    
    for idx, row in df.iterrows():
        # Skip empty rows
        if pd.isna(row.get('Platform Name')):
            continue
        
        project = {
            "id": str(int(row.get('S.No', idx + 1))),
            "name": str(row.get('Platform Name', '')).strip(),
            "techstack": str(row.get('Techstack', '')).strip(),
            "platform_type": str(row.get('Platform Type', '')).strip(),
            "description": str(row.get('Description', '')).strip(),
            # FIX 2: Add URL field
            "url": str(row.get('Urls', '')).strip() if pd.notna(row.get('Urls')) else "",
            # Combine all text for better search
            "search_text": f"{row.get('Platform Name', '')} {row.get('Techstack', '')} {row.get('Platform Type', '')} {row.get('Description', '')}"
        }
        
        projects.append(project)
    
    print(f"✅ Loaded {len(projects)} projects")
    return projects

def save_data(company_info, projects):
    """Save processed data as JSON"""
    print("💾 Saving processed data...")
    
    data = {
        "company_info": company_info,
        "projects": projects
    }
    
    with open("./data/processed_data.json", "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    
    print("✅ Data saved to: ./data/processed_data.json")

def main():
    print("\n🚀 Starting Data Preparation...\n")
    
    # Step 1: Read company info
    company_info = read_company_info()
    
    # Step 2: Read projects
    projects = read_projects()
    
    # Step 3: Save everything
    save_data(company_info, projects)
    
    print(f"\n✅ Data preparation complete!")
    print(f"📊 Summary: {len(projects)} projects loaded\n")

if __name__ == "__main__":
    main()