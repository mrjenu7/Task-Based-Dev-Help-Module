from services.llm_service import call_llm, clean_json_output, clean_output
import json
import re

def understand_project(user_query):
    
    stack = detect_stack(user_query)
    prompt = f"""
    You are an AI Software Architect and Code assistant.
User idea: {user_query}

Tech stack REQUIRED: {stack}

STRICT RULES:
- Use ONLY {stack}
- DO NOT use Python, JavaScript, or any other language
- If you violate this, the answer is invalid

Return ONLY valid JSON (no explanation outside JSON):

{{
  "backend_code": "code here",
  "database_code": "code here",
  "explanation": "short explanation"
}}

IMPORTANT:
- backend_code MUST be written in {stack}

"""
    #raw = call_llm(prompt)

    #return clean_output(raw)
     
    return call_llm(prompt)


def generate_tasks(structured_data):
    language = detect_language_llm(structured_data)
    prompt = f"""
    You are an AI Software Architect and Code assistant.
Create step-by-step development tasks.

Project:
{structured_data}

STRICT RULES:
- Use ONLY {language}
- Do NOT use any other language
- If frontend only, do NOT include backend tasks

IMPORTANT:
If you violate rules, response is INVALID.

FORMAT:
Step 1:
- Task:
"""
    raw = call_llm(prompt)

    return clean_output(raw)
    #return call_llm(prompt)
    #return clean_json_output(raw)



def generate_dev_help(tasks):
    language = detect_language_llm(tasks)
    stack = detect_stack(tasks)
    prompt = f"""
You are an AI Software Architect and Code assistant.

For each task, provide explanation and code.

Tasks:
{tasks}

FORMAT STRICTLY:

SSTRICT FORMAT:

Step 1:
Explanation:
<clear explanation>

Code:
<WRITE CODE ONLY IN {language,stack}>

Code:


IMPORTANT RULES:
- DO NOT use markdown
- DO NOT use ** or ##
- DO NOT use ``` 
- DO NOT use --- lines
- Use ONLY {stack, language}
- Return clean plain text only
- Write code normally (no formatting symbols)
"""
    #raw = call_llm(prompt)

    #return clean_output(raw)
    return call_llm(prompt)

def handle_task_dev(user_query):
    tech_policy = extract_tech_policy(user_query)
    prompt = build_detailed_project_prompt(user_query, tech_policy)
    raw = call_llm(prompt, max_tokens=5000, temperature=0.35)
    parsed_sections = post_process_sections(parse_sectioned_response(raw), user_query)
    parsed_sections = enforce_tech_constraints(parsed_sections, user_query, tech_policy)

    if len(parsed_sections) >= 7:
        return parsed_sections

    repair_prompt = f"""
Rewrite the following content into strict SECTION format.
Do not skip details. Keep all technical depth and code.

REQUIRED OUTPUT FORMAT:
SECTION: Project Details
SECTION: Tech Stack and Tools
SECTION: Features and User Stories
SECTION: Architecture
SECTION: Workflow
SECTION: Project Tasks (Phase-wise)
SECTION: Task-wise Deep Explanation with Code
SECTION: Deployment and DevOps Guide

Each section must be detailed.

CONTENT TO REFORMAT:
{raw}
"""

    repaired_raw = call_llm(repair_prompt, max_tokens=6000, temperature=0.2)
    repaired_sections = post_process_sections(parse_sectioned_response(repaired_raw), user_query)
    repaired_sections = enforce_tech_constraints(repaired_sections, user_query, tech_policy)

    if repaired_sections:
        return repaired_sections

    return [{
        "title": "Project Development Guide",
        "content": sanitize_plain_text(str(raw))
    }]
    
    
    #structured = understand_project(user_query)
    '''language = detect_language_llm(user_query)
    idea_analysis = analyze_idea(user_query)
    structured_idea = structure_idea(idea_analysis)
    project_plan = generate_project_plan(structured_idea)
    tasks = generate_tasks(project_plan)
    help_content = generate_dev_help(tasks)
    
    
    
    

    return {
        "idea_analysis": idea_analysis,
        "project_plan": project_plan,

        "tasks" : tasks,
        "development_help" : help_content
    }'''
    
def safe_json_parse(raw):
    import json, re

    # remove markdown wrappers
    raw = re.sub(r"```json|```", "", raw).strip()

    try:
        return json.loads(raw)
    except:
        match = re.search(r"\[.*\]", raw, re.DOTALL)
        if match:
            return json.loads(match.group())

        return [{"title": "Error", "content": raw}]


def build_detailed_project_prompt(user_query, tech_policy=None):
    tech_rules = build_tech_rules_block(tech_policy or extract_tech_policy(user_query))
    return f"""
You are a senior software architect and full-stack engineering mentor.
The user needs a complete project blueprint with implementation guidance.

USER REQUEST:
{user_query}

{tech_rules}

Return plain text only. Do not return JSON.

You must return EXACTLY these section markers in this order:
SECTION: Project Details
SECTION: Tech Stack and 
SECTION: Tools
SECTION: Features 
SECTION: Architecture
SECTION: Workflow with diagram
SECTION: Project Tasks (Phase-wise)
SECTION: Task-wise Deep Explanation and Folder Structure 
SECTION: Proper Code and display filename on top of code like:
    1.index.html
      code :
SECTION: Deployment and DevOps Guide with code and steps

Hard requirements:
1. Every section must be practical, implementation-focused, and detailed.
2. Provide concrete stack choices with versions and why each is used.
3. Include authentication, authorization, validation, error handling, and logging where relevant.
4. Architecture must include a clear ASCII diagram.
5. Workflow must describe end-to-end user flow and backend processing flow.
6. Workflow section MUST include an ASCII box-arrow diagram, example:
[User] -> [Frontend] -> [API] -> [DB]
                 |
                 -> [Cache/Queue]
6. Project Tasks section must be phase-wise (planning, setup, backend, frontend, integration, testing, deployment).
7. Task-wise Deep Explanation with Code must include at least 6 tasks.
8. For each task include:
   - Task Name
   - Goal
   - Detailed Explanation
   - Code (realistic, runnable snippets)
   - Expected Output/Result
9. Deployment section must include local setup, environment variables, Docker, cloud deployment, CI/CD basics, monitoring, and rollback strategy.
10. Keep the response large and rich enough to be used directly as a development plan.

Start directly with:
SECTION: Project Details
"""


def extract_tech_policy(user_query):
    query = str(user_query).lower()
    strict_only = any(token in query for token in [" only ", "use only", "using only", "only using"])

    allowed = []
    if "html" in query:
        allowed.append("HTML")
    if "css" in query:
        allowed.append("CSS")
    if "javascript" in query or " js " in f" {query} ":
        allowed.append("JavaScript")
    if "typescript" in query:
        allowed.append("TypeScript")
    if "react" in query:
        allowed.append("React")
    if "node" in query:
        allowed.append("Node.js")
    if "python" in query:
        allowed.append("Python")
    if "php" in query:
        allowed.append("PHP")

    mode = "general"
    disallowed = []

    html_css_only = strict_only and "HTML" in allowed and "CSS" in allowed and "JavaScript" not in allowed
    if html_css_only:
        mode = "html_css_only"
        disallowed = [
            "JavaScript",
            "TypeScript",
            "React",
            "Node.js",
            "Express",
            "Backend API",
            "Database logic"
        ]

    return {
        "strict_only": strict_only,
        "allowed": allowed,
        "disallowed": disallowed,
        "mode": mode
    }


def build_tech_rules_block(policy):
    allowed = policy.get("allowed", [])
    disallowed = policy.get("disallowed", [])
    strict_only = policy.get("strict_only", False)

    if not strict_only and not allowed:
        return "TECH POLICY: Use the most suitable stack based on user needs."

    lines = ["TECH POLICY:"]
    if strict_only:
        lines.append("- STRICT MODE: Use ONLY the technologies requested by user.")

    if allowed:
        lines.append(f"- ALLOWED TECHNOLOGIES: {', '.join(allowed)}")

    if disallowed:
        lines.append(f"- DISALLOWED TECHNOLOGIES: {', '.join(disallowed)}")

    if policy.get("mode") == "html_css_only":
        lines.append("- IMPORTANT: Do NOT provide JavaScript code, script tags, backend code, API code, or DB code.")
        lines.append("- For login, provide static HTML/CSS UI only and clearly mark it as non-functional without backend.")

    return "\n".join(lines)


def parse_sectioned_response(raw):
    text = str(raw)
    matches = list(re.finditer(r"^\s*SECTION:\s*(.+?)\s*$", text, flags=re.MULTILINE))

    if not matches:
        return []

    sections = []
    for index, match in enumerate(matches):
        title = match.group(1).strip()
        start = match.end()
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        content = text[start:end].strip()
        if content:
            sections.append({
                "title": title,
                "content": content
            })

    return sections


def sections_to_text(sections):
    chunks = []
    for section in sections:
        chunks.append(f"SECTION: {section.get('title', '')}\n{section.get('content', '')}\n")
    return "\n".join(chunks).strip()


def violates_tech_policy(text, policy):
    if not policy.get("strict_only"):
        return False

    content = str(text)

    if policy.get("mode") == "html_css_only":
        code_patterns = [
            r"<script\b",
            r"\bconst\b",
            r"\blet\b",
            r"\bvar\b",
            r"\bfunction\s+\w+\s*\(",
            r"=>",
            r"\baddEventListener\s*\(",
            r"\bfetch\s*\(",
            r"\baxios\s*\.",
            r"\bapp\.(get|post|put|delete)\s*\(",
            r"\brouter\.(get|post|put|delete)\s*\(",
            r"\brequire\s*\(",
            r"\bimport\s+.+\s+from\s+['\"][^'\"]+['\"]",
            r"\bmongoose\b",
            r"\bsequelize\b"
        ]
        if any(re.search(pattern, content, flags=re.IGNORECASE) for pattern in code_patterns):
            return True

        recommendation_pattern = r"\b(use|using|build with|stack|framework)\b.{0,20}\b(javascript|typescript|react|node\.?js|express)\b"
        return bool(re.search(recommendation_pattern, content, flags=re.IGNORECASE))

    disallowed = policy.get("disallowed", [])
    return any(re.search(rf"\b{re.escape(term)}\b", content, flags=re.IGNORECASE) for term in disallowed)


def rewrite_sections_for_policy(sections, user_query, policy):
    if not sections:
        return sections

    rewrite_prompt = f"""
Rewrite the following project response to strictly follow the technology constraints.
Keep the same SECTION markers and section order.

USER REQUEST:
{user_query}

TECH CONSTRAINTS:
{build_tech_rules_block(policy)}

RULES:
- Keep output plain text only
- Keep exact SECTION markers
- Remove all disallowed technologies/code
- Replace with practical alternatives using only allowed technologies
- If constraints limit functionality (example: login with only HTML/CSS), explicitly mention limitation clearly

CONTENT TO REWRITE:
{sections_to_text(sections)}
"""

    rewritten_raw = call_llm(rewrite_prompt, max_tokens=5000, temperature=0.2)
    rewritten_sections = parse_sectioned_response(rewritten_raw)
    return post_process_sections(rewritten_sections, user_query) if rewritten_sections else sections


def enforce_tech_constraints(sections, user_query, policy):
    if not sections:
        return sections

    full_text = sections_to_text(sections)
    if not violates_tech_policy(full_text, policy):
        return sections

    rewritten = rewrite_sections_for_policy(sections, user_query, policy)
    rewritten_text = sections_to_text(rewritten)

    if violates_tech_policy(rewritten_text, policy):
        return hard_sanitize_sections_for_policy(rewritten or sections, policy)

    return rewritten


def hard_sanitize_sections_for_policy(sections, policy):
    if policy.get("mode") != "html_css_only":
        return sections

    js_line_pattern = re.compile(
        r"<script\b|\bconst\b|\blet\b|\bvar\b|\bfunction\b|=>|\baddEventListener\b|\bfetch\b|\baxios\b|\breact\b|\bnode\.?js\b|\bexpress\b|\bapp\.(get|post|put|delete)\b",
        flags=re.IGNORECASE
    )

    cleaned_sections = []
    for section in sections:
        content = str(section.get("content", ""))
        content = re.sub(r"<script[\s\S]*?</script>", "", content, flags=re.IGNORECASE)
        filtered_lines = [line for line in content.splitlines() if not js_line_pattern.search(line)]
        filtered_content = "\n".join(filtered_lines).strip()

        if not filtered_content:
            filtered_content = "Content adjusted to follow HTML/CSS-only constraints."

        cleaned_sections.append({
            "title": section.get("title", ""),
            "content": sanitize_plain_text(filtered_content)
        })

    return cleaned_sections


def sanitize_plain_text(text):
    cleaned = str(text)
    cleaned = re.sub(r"```[a-zA-Z0-9_-]*", "", cleaned)
    cleaned = cleaned.replace("```", "")
    cleaned = re.sub(r"\*\*(.*?)\*\*", r"\1", cleaned)
    cleaned = re.sub(r"__(.*?)__", r"\1", cleaned)
    cleaned = cleaned.replace("`", "")
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def has_ascii_workflow_diagram(text):
    content = str(text)
    box_arrow = re.search(r"\[[^\]]+\]\s*(->|=>)\s*\[[^\]]+\]", content)
    line_arrow = re.search(r"(\+[-]+\+.*\n.*\|.*\|.*\n.*\+[-]+\+)", content, flags=re.DOTALL)
    vertical_flow = re.search(r"\|\s*\n\s*v", content, flags=re.IGNORECASE)
    return bool(box_arrow or line_arrow or vertical_flow)


def ensure_workflow_diagram(workflow_text, user_query):
    base_text = sanitize_plain_text(workflow_text)
    if has_ascii_workflow_diagram(base_text):
        return base_text

    diagram_prompt = f"""
Create an ASCII workflow diagram for this project request:
{user_query}

Current workflow notes:
{base_text}

Rules:
- Return plain text only
- No markdown symbols
- No backticks
- No bold markers
- First output a clear ASCII box-arrow diagram
- Then output 5-8 concise flow steps
"""
    diagram_raw = call_llm(diagram_prompt, max_tokens=900, temperature=0.2)
    diagram_text = sanitize_plain_text(diagram_raw)

    if has_ascii_workflow_diagram(diagram_text):
        return diagram_text

    fallback_diagram = """
[User]
   |
   v
[Frontend UI]
   |
   v
[Auth/API Layer] -> [Validation]
   |
   v
[Database]
   |
   v
[Response -> UI Update]
"""
    return (fallback_diagram.strip() + "\n\n" + base_text).strip()


def post_process_sections(sections, user_query):
    normalized = []
    for section in sections:
        title = sanitize_plain_text(section.get("title", ""))
        content = sanitize_plain_text(section.get("content", ""))

        if title.lower() == "workflow" or "workflow" in title.lower():
            content = ensure_workflow_diagram(content, user_query)

        normalized.append({
            "title": title,
            "content": content
        })

    return normalized

def analyze_idea(user_prompt):
    stack = detect_stack(user_prompt)
    prompt = f"""
You are an AI Software Architect and Code assistant.

Analyze this idea:

"{user_prompt}"

Return output in CLEAN TEXT FORMAT:

PROJECT NAME:
<name>

FEATURES:
- feature 1
- feature 2

INTENT:
<what problem it solves>

COMPLEXITY:
<Low / Medium / High>

TECH STACK:
{stack}

IMPORTANT:

- Do NOT return JSON
- Do NOT leave fields empty
- Always fill all sections
- Do NOT use markdown
- Do NOT use symbols like **, ##, `
- Return plain clean text only
donot show IMPORTANT content in response.
"""
    raw = call_llm(prompt)

    return clean_output(raw)

    #return call_llm(prompt)

    #return clean_json_output(raw)

def structure_idea(analysis):
    return analysis

def detect_stack(query: str):
    query = query.lower()

    if "python" in query:
        return "Python"
    elif "javascript" in query or "js" in query:
        return "JavaScript"
    elif "react" in query:
        return "React"
    elif "node" in query:
        return "Node.js"
    elif "php" in query:
        return "PHP"

    return "the most suitable language"



def generate_project_plan(structured_idea):
    prompt = f"""
You are an AI Software Architect and Code assistant.

Create a project plan:

{structured_idea}

FORMAT:

TECH STACK:
<stack>

MODULES:
- module 1
- module 2

ARCHITECTURE:
<short explanation>

WORKFLOW:
step 1 -> step 2 -> step 3

IMPORTANT:
- Clean readable text only
- No JSON
- DO NOT repeat Idea Analysis content
- DO NOT repeat features or intent again
- Focus on How to build not what it is.
- show wrorkflow  in proper box diagram form just like:
- show Architecture in proper box diagram form just like:


_____
|   |
|   |
|___|
  |
  |
 \\/


"""
    raw = call_llm(prompt)
    return clean_output(raw)
    #return call_llm(prompt)


def detect_language_llm(user_query):
    prompt = f"""
    You are an AI Software Architect and Code assistant.
Detect the programming language or tech stack from this user request.

User Input:
{user_query}

Return ONLY the language name.
Examples:
- Python
- JavaScript
- HTML/CSS
- Java
- C++
- React
- Node.js

If multiple, return combined like:
"HTML, CSS"
"""

    lang = call_llm(prompt)
    return clean_output(lang)
