from __future__ import annotations
from .agents import route_task, vision_agent, coding_agent, general_agent, knowledge_agent, file_manager_agent, file_content_agent, _infer_generated_path, _clean_generated_file
from .file_manager import (
    list_files, read_file, search_files, write_file, create_file, delete_path,
    move_path, copy_path, make_directory, create_excel_file, create_word_file, append_word_file, execute_terminal,
)

from .model_manager import ModelManager


PATH_REQUIRED_ACTIONS = {
    "read",
    "write",
    "create_file",
    "generate_file",
    "modify",
    "delete",
    "rename",
    "move",
    "copy",
    "mkdir",
    "terminal",

    # PDF
    "pdf_info",
    "read_pdf",
    "ocr_pdf_page",
    "summarize_pdf_page",

    # DOCX
    "read_docx",
    "write_docx",

    # XLSX
    "read_xlsx",
    "write_xlsx",

    # IMAGE
    "ocr_image",
}


def _page(item):
    value = item.get('page', item.get('page_number', item.get('query', 1)))
    try:
        return max(0, int(value))
    except (TypeError, ValueError):
        raise ValueError('Document page must be a non-negative integer.')


def _document_operation(item):
    """Load optional document dependencies only when a document action is used."""
    try:
        from . import documents
    except ImportError as exc:
        raise RuntimeError(
            'Document tools require optional packages. Install the document dependencies '
            'from requirements.txt and try again.'
        ) from exc

    action = item.get('action', '')
    path = item.get('path', '')
    if action == 'pdf_info':
        return documents.pdf_info(path)
    if action == 'read_pdf':
        return documents.read_pdf(path, _page(item))
    if action == 'ocr_pdf_page':
        return documents.ocr_pdf_page(path, _page(item))
    if action == 'summarize_pdf_page':
        return documents.summarize_pdf_page(path, _page(item))
    if action == 'read_docx':
        return documents.read_docx(path)
    if action == 'write_docx':
        content = str(item.get('content') or '').strip()
        if not content:
            raise ValueError('write_docx needs content.')
        return documents.write_docx(path, content)
    if action == 'read_xlsx':
        return documents.read_xlsx(path, str(item.get('query') or ''))
    if action == 'write_xlsx':
        rows = item.get('content')
        if not rows:
            raise ValueError('write_xlsx needs rows as a JSON array of arrays.')
        return documents.write_xlsx(path, rows, sheet=str(item.get('query') or 'Sheet1'))
    if action == 'ocr_image':
        return documents.ocr_image(path)
    raise ValueError(f'Unsupported document action: {action}')

def _operation(manager, item):
    action = item.get('action', '')
    if action in {'read','write','create_file','create_excel','create_word','append_word','generate_code','generate_file','modify','delete','rename','move','copy','mkdir'} and not str(item.get('path') or '').strip():
        raise ValueError('Path is empty.')
    if action == 'list':
        return list_files(item.get('path') or None)
    if action == 'read':
        return read_file(item['path'])
    if action == 'search':
        return search_files(item['query'], item.get('path') or None)
    if action == 'write':
        return write_file(item['path'], item.get('content', ''), overwrite=bool(item.get('overwrite', True)))
    if action == 'generate_code':
        content = item.get('content') or item.get('instruction') or ''
        if not content.strip():
            raise ValueError('Generated code content is empty.')
        return write_file(item['path'], content, overwrite=True)
    if action == 'create_file':
        return create_file(item['path'])
    if action == 'create_excel':
        return create_excel_file(item['path'], item.get('content') or [])
    if action == 'create_word':
        content = item.get('content') or item.get('instruction') or ''
        return create_word_file(item['path'], content)
    if action == 'append_word':
        return append_word_file(item['path'], item.get('content') or item.get('instruction') or '')
    if action == 'generate_file':
        raise ValueError('Model-generated file content is disabled for file operations. Provide explicit content.')
    if action == 'modify':
        raise ValueError('Model-generated file modification is disabled. Provide explicit content.')
    if action == 'delete':
        return delete_path(item['path'])
    if action in ('rename', 'move'):
        return move_path(item['path'], item['new_path'])
    if action == 'copy':
        return copy_path(item['path'], item['new_path'])
    if action == 'mkdir':
        return make_directory(item['path'])
    if action == 'terminal':
        return execute_terminal(item['command'], item.get('cwd') or None)
    if action in {
        'pdf_info', 'read_pdf', 'ocr_pdf_page', 'summarize_pdf_page',
        'read_docx', 'write_docx', 'read_xlsx', 'write_xlsx', 'ocr_image',
    }:
        return _document_operation(item)

    raise ValueError(f'Unsupported file action: {action}')


def run(state):
    manager = state.get('runtime_manager') or ModelManager(state.get('event_callback'))
    prompt = state['user_prompt']
    handoffs = []
    history = state.get('history') or []
    route = route_task(prompt, bool(state.get('has_image')), history)
    if route == 'general':
        knowledge_handoffs = knowledge_agent(manager, prompt)
        if knowledge_handoffs:
            route = 'knowledge'
            handoffs.extend(knowledge_handoffs)
    state['route'] = route
    route_role = 'vision' if route == 'vision_coding' else ('general' if route == 'knowledge' else route)
    manager.emit('route', f'Route → {route}', route_role, manager.model_name(route_role))

    if route in {'vision', 'vision_coding'}:
        image = state.get('image_bytes')
        if not image:
            raise ValueError('Vision route selected, but the image could not be loaded. Please upload the image again.')
        handoff = vision_agent(manager, image, prompt)
        handoffs.append(handoff)

        if route == 'vision_coding':
            manager.emit('handoff', 'Vision → Coding: structured problem transferred', 'coding', manager.model_name('coding'))
            import re
            wants_file = bool(re.search(r'\b(create|make|write|save|generate)\b.*\bfile\b|\bfile\b.*\b(create|make|write|save|generate)\b', prompt.lower()))
            if wants_file:
                path = _infer_generated_path(prompt)
                manager.emit('handoff', f'Vision → Coding → File: generating {path}', 'coding', manager.model_name('coding'))
                content = _clean_generated_file(
                    coding_agent(manager, prompt, handoffs, file_only=True, history=history)
                )
                written = write_file(path, content, overwrite=True)
                manager.emit('operation', f'✓ generated {path}', 'file_manager', manager.model_name('file_manager'))
                answer = f'Created `{path}` with generated code from the image.'
                state.update(answer=answer, final_answer=answer, model=manager.model_name('coding'), handoffs=handoffs, artifacts=[{'action':'generate_file','path':path,'success':True,'result':written}])
            else:
                answer = coding_agent(manager, prompt, handoffs, history=history)
                state.update(answer=answer, final_answer=answer, model=manager.model_name('coding'), handoffs=handoffs, artifacts=[])
            state.pop('image_bytes', None)
            return state

        manager.emit('handoff', 'Vision → General: visual evidence transferred', 'vision', manager.model_name('vision'))
        result = general_agent(manager, prompt, handoffs, history=history)
        state.update(answer=result['answer'], final_answer=result['answer'], model=result['model'], handoffs=handoffs, artifacts=[])
        state.pop('image_bytes', None)
        return state

    if route == 'coding':
        manager.emit('handoff', 'Coding task → Coding model', 'coding', manager.model_name('coding'))
        answer = coding_agent(manager, prompt, handoffs, history=history)
        state.update(
            answer=answer,
            final_answer=answer,
            model=manager.model_name('coding'),
            handoffs=handoffs,
            artifacts=[]
        )
        return state

    if route == 'file_manager':
        ops = file_manager_agent(prompt, history=history)
        results = []
        for item in ops:
            try:
                if item['action'] == 'generate_code':
                    generated = _clean_generated_file(
                        coding_agent(manager, item.get('instruction') or prompt, [], file_only=True, history=history)
                    )
                    if len(generated) < 10:
                        raise ValueError('The coding agent returned empty or incomplete code.')
                    item['content'] = generated
                if item['action'] in {'create_word', 'append_word'} and not item.get('content'):
                    item['content'] = file_content_agent(manager, item.get('instruction') or prompt, history=history)
                value = _operation(manager, item)
                # Never claim a filesystem mutation succeeded unless the target exists.
                if item['action'] in {'create_file','create_excel','create_word','append_word','generate_code','generate_file','write','modify','mkdir'}:
                    from .file_manager import safe_path
                    target = safe_path(item.get('path',''))
                    if not target.exists():
                        raise IOError(f"Operation reported success but target was not created: {target}")
                elif item['action'] in {'move','copy','rename'}:
                    from .file_manager import safe_path
                    target = safe_path(item.get('new_path',''))
                    if not target.exists():
                        raise IOError(f"Operation reported success but destination was not created: {target}")
                results.append({'action': item['action'], 'path': item.get('path', ''), 'success': True, 'result': value})
                manager.emit('operation', f"✓ {item['action']} completed", 'file_manager', manager.model_name('file_manager'))
            except Exception as exc:
                results.append({'action': item.get('action'), 'path': item.get('path', ''), 'success': False, 'error': str(exc)})
                manager.emit('operation_error', f"✕ {item.get('action')} · {exc}", 'file_manager', manager.model_name('file_manager'))

        state['operations'] = ops
        state['operation_results'] = results
        state['model'] = manager.model_name('file_manager')
        state['artifacts'] = results
        
        succeeded = sum(1 for result in results if result['success'])
        failed = len(results) - succeeded
        
        if not results:
            answer = (
                "I couldn't identify a safe file/folder operation from that request. "
                "Try a request such as 'create project/hello.py', 'modify project/app.py', "
                "'rename a.txt to b.txt', or 'move folder A to folder B'."
            )
        elif failed:
            failed_items = [
                f"{r.get('action', 'operation').replace('_', ' ')} on {r.get('path', '')}: {r.get('error', 'Unknown error')}"
                for r in results if not r.get('success')
            ]
            answer = f"I completed {succeeded} of {len(results)} file operation(s). {failed} failed."
            if failed_items:
                answer += " " + " | ".join(failed_items)
        else:
            completed_items = [
                f"{r.get('action', 'operation').replace('_', ' ')} on {r.get('path', '')} ({r.get('result')})"
                for r in results if r.get('success')
            ]
            answer = f"Done — {succeeded} file operation(s) completed successfully."
            if completed_items:
                answer += " " + " | ".join(completed_items)
        
        state['answer'] = answer
        state['final_answer'] = answer  # Add this
        return state

    if route == 'knowledge':
        result = general_agent(manager, prompt, handoffs, history=history)
        state.update(
            answer=result['answer'],
            final_answer=result['answer'],
            model=result['model'],
            handoffs=handoffs,
            artifacts=[],
        )
        return state

    # General chat
    result = general_agent(manager, prompt, [], history=history)
    state.update(
        answer=result['answer'],
        final_answer=result['answer'],  # Add this
        model=result['model'],
        artifacts=[]
    )
    return state