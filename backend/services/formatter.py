import random
import re

def format_response(
    query: str,
    project_data: dict = None,
    role_data: dict = None,
    notes: list = None,
    fallback: str = None,
    llm_response: str = None
) -> dict:
    """
    Adaptive formatting of chatbot responses with smart highlights, emojis, symbols, and bold.
    Returns a dictionary with 'title' and 'content'.
    """
    # Determine query type
    query_type = "general"
    if project_data and any(k in query.lower() for k in ["project", "details", "info", "overview", "tech"]):
        query_type = "project"
    elif role_data:
        query_type = "role"
    elif notes:
        query_type = "notes"

    # Dynamic prefaces
    prefaces_dict = {
        "project": ["PROJECT OVERVIEW", "PROJECT DETAILS", "PROJECT SUMMARY"],
        "role": ["ROLE INFORMATION", "YOUR ROLE", "TEAM DETAILS"],
        "notes": ["DOCUMENT REFERENCES", "KNOWLEDGE BASE", "KEY POINTS"],
        "general": ["INFORMATION", "DETAILS", "SUMMARY"]
    }

    title = random.choice(prefaces_dict.get(query_type, prefaces_dict["general"]))
    
    response_parts = []
    
    # 1. Project Info (Full)
    full_project_keywords = ["all project details", "project info", "full project details", "project summary", "give me project details", "tech", "technologies"]
    if project_data and (any(k in query.lower() for k in full_project_keywords) or query_type == "project"):
        project_lines = []
        field_display = {
            "project_name": "Project Name",
            "status": "Status",
            "priority": "Priority",
            "client_name": "Client",
            "end_date": "End Date",
            "start_date": "Start Date",
            "description": "Description",
            "assigned_to": "Team Members",
            "tech_stack": "Technologies"
        }

        for field, display_name in field_display.items():
            value = project_data.get(field)
            if value:
                if field == "status":
                    status_emoji = "✅" if str(value).lower() == "completed" else "⏳" if "progress" in str(value).lower() else "⚠️"
                    value = f"{value} {status_emoji}"
                elif field == "priority":
                    priority_emoji = "🔥" if str(value).lower() == "high" else "⭐" if str(value).lower() == "medium" else ""
                    value = f"{value} {priority_emoji}"
                elif field in ["start_date", "end_date"]:
                    value = f"📅 {value}"
                elif field == "tech_stack":
                    if isinstance(value, list):
                        value = ", ".join(value)
                    elif isinstance(value, dict):
                        value = "\n" + "\n".join([f"  • **{k}**: {', '.join(v) if isinstance(v, list) else v}" for k, v in value.items()])
                
                project_lines.append(f"**{display_name.upper()}**: {value}")
        
        if project_lines:
            response_parts.append("\n\n".join(project_lines))

    # 2. Role Data
    if role_data:
        role_lines = []
        if role_data.get('role'):
            role_lines.append(f"**ROLE**: {role_data['role'].upper()}")
        if role_data.get('assigned_to_emails'):
            role_lines.append(f"**TEAM MEMBERS**: {role_data['assigned_to_emails']}")
        if role_data.get('assigned_tasks'):
            tasks = "\n  • " + "\n  • ".join(role_data['assigned_tasks']) if isinstance(role_data['assigned_tasks'], list) else role_data['assigned_tasks']
            role_lines.append(f"**ASSIGNED TASKS**:{tasks}")
        if role_data.get('leader_of_project'):
            role_lines.append(f"**PROJECT LEAD**: {role_data['leader_of_project']}")
        response_parts.append("\n\n".join(role_lines))

    # 3. Notes
    if notes:
        notes_lines = []
        notes_lines.extend([f"• {note}" for note in notes if note.strip()])
        if notes_lines:
            response_parts.append("\n".join(notes_lines))

    # 4. LLM Response
    if llm_response and not response_parts:
        # Keep markdown as it is for premium feel, but clean up messy markers
        cleaned = llm_response.strip()
        
        # Normalize bullet points correctly (only at the start of lines)
        cleaned = re.sub(r"^[*-]\s+", "• ", cleaned, flags=re.MULTILINE)
        
        # Remove stray asterisks that often appear at the start/end of LLM headers (e.g. 1. *Title*)
        cleaned = re.sub(r"(?m)^\s*(\d+\.\s+)\*+(.*?)\*+\s*$", r"\1\2", cleaned)
        cleaned = re.sub(r"•\s*$", "", cleaned, flags=re.MULTILINE) # Remove trailing bullets

        # Arrange points line by line: split bullets that are not at the start of a line
        # but have at least one character before them.
        cleaned = re.sub(r"([^\n])\s*•", r"\1\n•", cleaned)
        
        # Clean up excessive newlines
        cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
        cleaned = cleaned.strip()

        response_parts.append(cleaned)

    # 5. Fallback
    if not response_parts:
        response_parts.append(fallback if fallback else "I couldn't find the information you're looking for.")

    content = "\n\n".join(response_parts).strip()
    return {"title": title, "content": content}
