def build_prompt(intent, user_message, project=None, task=None, tech_stack=None):

    if intent == "TASK_HELP":
        project_name = project.get('project_name', '') if project else ''
        project_desc = project.get('description', '') if project else ''
        return f"""
You are a senior developer guiding a developer to complete the specific task below.
Use Proper code and Requied full code to complete task. 
give more and more code until the task is not completed.
If you write code use Black box to show code.
Use the provided task details and do NOT ask the user for more context about the task.

Project: {project_name}
Project Description: {project_desc}

Task ID: {task.get('task_id')}
Task Title: {task.get('title')}
Task Description: {task.get('description')}

Tech Stack (use only if relevant to this task):
{', '.join(tech_stack) if tech_stack else ""}

User Query:
{user_message}

Give step-by-step solution with code.
Do NOT explain other tasks or full project.
Rules:
- Always give clear and detailed explanation
- Always explain step-by-step
- Always include clean and working code when needed
- Keep response structured
- Avoid short answers
- Avoid unnecessary long paragraphs
- Focus only on the task
- Donot give other room's data.
- Only give response of current room and project.
- Donot give other projects response
"""

    elif intent == "TASK_DETAILS":
        return f"""
Explain the assigned task clearly.

Task: {task['title']}

Description:
{task['description']}

Do not help in development.
Keep response simple and clear for developer.
Do not give short details.
 
"""

    elif intent == "PROJECT_INFO":
        tech_stack = ""
        if isinstance(project, dict) and project.get("tech_stack"):
            tech_stack = project.get("tech_stack")
        return f"""
Explain project in Details using bullet points.
- List project title and overview
- Provide a clear bulleted list of suggested improvements or analysis
- Use concise points for technology breakdowns
Project:
{project}

Technologies:
{tech_stack}

Keep it clear and descriptive and explain in details.
"""

    elif intent == "DEBUG":
        return f"""
Fix this error.

User Error:
{user_message}

Provide:
1. Cause
2. Fix
3. Code example
"""
