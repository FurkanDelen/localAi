import os
os.chdir(r'C:\Users\furka\Desktop\english-game\local-ai')

content = open('server/main.py', encoding='utf-8').read()

# FIX 1: Add history field to TeacherChatRequest
old1 = ('class TeacherChatRequest(BaseModel):\n'
        '    message: str = Field(..., min_length=1)\n'
        '    session_id: Optional[str] = None\n'
        '    use_rag: bool = True\n'
        '    temperature: float = Field(0.7, ge=0.0, le=1.0)\n'
        '    save_to_db: bool = True')
new1 = ('class TeacherChatRequest(BaseModel):\n'
        '    message: str = Field(..., min_length=1)\n'
        '    session_id: Optional[str] = None\n'
        '    history: list = []\n'
        '    use_rag: bool = True\n'
        '    temperature: float = Field(0.7, ge=0.0, le=1.0)\n'
        '    save_to_db: bool = True')

if old1 in content:
    content = content.replace(old1, new1, 1)
    print('FIX1 OK - added history field to TeacherChatRequest')
else:
    print('FIX1 SKIP - already has history or not found')

# FIX 2: Replace generate_stream (no history) with chat_stream (with history)
old2 = ('    full_prompt = (\n'
        '        f"{system}\\n\\n"\n'
        '        f"Student: {request.message}\\n"\n'
        '        f"Teacher:"\n'
        '    )\n'
        '\n'
        '    # Shorter token budget for simple intents\n'
        '    max_tok = 150 if intent in ("greeting", "casual", "self_intro") else 400\n'
        '\n'
        '    async def event_stream():\n'
        '        full_reply = []\n'
        '        try:\n'
        '            for token in ollama_client.generate_stream(\n'
        '                prompt=full_prompt,\n'
        '                temperature=0.7,\n'
        '                max_tokens=max_tok,\n'
        '            ):')
new2 = ('    # Build messages with history — AI sees full conversation context\n'
        '    # This fixes hallucination: AI no longer analyzes its own examples\n'
        '    session_id_stream = request.session_id or ""\n'
        '    # Load DB history if no history provided in request\n'
        '    stream_history = list(request.history) if getattr(request, "history", None) else []\n'
        '    if not stream_history and session_id_stream:\n'
        '        try:\n'
        '            from data.database import get_db_connection\n'
        '            conn = get_db_connection()\n'
        '            rows = conn.execute(\n'
        '                "SELECT role, content FROM messages WHERE conversation_id = "\n'
        '                "(SELECT id FROM conversations WHERE session_id=? LIMIT 1) "\n'
        '                "ORDER BY created_at DESC LIMIT 20",\n'
        '                (session_id_stream,)\n'
        '            ).fetchall()\n'
        '            conn.close()\n'
        '            stream_history = [{"role": r[0], "content": r[1]} for r in reversed(rows)]\n'
        '        except Exception:\n'
        '            pass\n'
        '\n'
        '    # Inject conversation state context into system prompt\n'
        '    from server.session_state import get_state, is_follow_up, extract_topic_from_message\n'
        '    st = get_state(session_id_stream) if session_id_stream else None\n'
        '    if st:\n'
        '        state_block = st.to_context_block()\n'
        '        if state_block:\n'
        '            system += "\\n\\n[Conversation State]\\n" + state_block\n'
        '        # Update state\n'
        '        new_topic = extract_topic_from_message(request.message)\n'
        '        if new_topic and intent not in ("casual","greeting","current_info","self_intro"):\n'
        '            st.update_topic(new_topic, intent)\n'
        '        elif is_follow_up(request.message) and st.active_topic:\n'
        '            pass  # keep existing state\n'
        '\n'
        '    # Build chat messages — system + history + current user message\n'
        '    stream_messages = [{"role": "system", "content": system}]\n'
        '    if stream_history:\n'
        '        stream_messages.extend(stream_history[-(20):])\n'
        '    stream_messages.append({"role": "user", "content": request.message})\n'
        '\n'
        '    # Save to DB\n'
        '    if getattr(request, "save_to_db", True) and session_id_stream:\n'
        '        try:\n'
        '            from data.database import get_db_connection\n'
        '            conn = get_db_connection()\n'
        '            conn.execute("INSERT OR IGNORE INTO conversations (session_id, title) VALUES (?,?)",\n'
        '                         (session_id_stream, "Teacher Chat"))\n'
        '            conn.execute("INSERT INTO messages (conversation_id, role, content) "\n'
        '                         "SELECT id,?,? FROM conversations WHERE session_id=? LIMIT 1",\n'
        '                         ("user", request.message, session_id_stream))\n'
        '            conn.commit()\n'
        '            conn.close()\n'
        '        except Exception:\n'
        '            pass\n'
        '\n'
        '    # Shorter token budget for simple intents\n'
        '    max_tok = 150 if intent in ("greeting", "casual", "self_intro") else 400\n'
        '\n'
        '    async def event_stream():\n'
        '        full_reply = []\n'
        '        try:\n'
        '            for token in ollama_client.chat_stream(\n'
        '                messages=stream_messages,\n'
        '                temperature=0.7,\n'
        '                max_tokens=max_tok,\n'
        '            ):')

if old2 in content:
    content = content.replace(old2, new2, 1)
    print('FIX2 OK - replaced generate_stream with chat_stream + history')
else:
    print('FIX2 FAIL - not found, checking...')
    idx = content.find('full_prompt = (')
    print('full_prompt at:', idx)
    idx2 = content.find('generate_stream')
    print('generate_stream at:', idx2)

open('server/main.py', 'w', encoding='utf-8').write(content)
print('WRITTEN')