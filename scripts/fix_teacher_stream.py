# fix_teacher_stream.py
# Fix /teacher/chat/stream to pass conversation history
import os
os.chdir(r'C:\Users\furka\Desktop\english-game\local-ai')

content = open('server/main.py', encoding='utf-8').read()

# 1. Fix TeacherChatRequest — add history field
old_model = '''class TeacherChatRequest(BaseModel):'''
# Find it and show context
idx = content.find('class TeacherChatRequest')
if idx >= 0:
    print('TeacherChatRequest found at:', idx)
    print(repr(content[idx:idx+300]))
else:
    print('TeacherChatRequest NOT FOUND')