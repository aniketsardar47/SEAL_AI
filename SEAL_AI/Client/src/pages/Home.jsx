import React, { useEffect, useRef, useState } from 'react';
import { ArrowUp, Paperclip, Square, X, Cpu, Eye, Code2, Brain } from 'lucide-react';
import logo from '../assets/logo.png';
import Sidebar from './Sidebar';
import { api } from '../api';

const pollRun = async (sid, onUpdate) => {
    for (; ;) {
        const run = await api.getRun(sid);
        onUpdate?.(run);

        // Backend returns the completed graph result directly with status=ok.
        if (run.status === 'ok' || run.status === 'done' || run.status === 'error' || run.status === 'failed') {
            return run;
        }
        await new Promise((resolve) => setTimeout(resolve, 500));
    }
};

export default function Home({
    onNavigate,
    chats,
    activeChatId,
    onSelectChat,
    onNewChat,
    onChatsChanged,
    backendReady = true,
    currentUser = null,
}) {
    const fileInputRef = useRef(null);
    const activeRunRef = useRef(null);

    const [selectedFile, setSelectedFile] = useState(null);
    const [prompt, setPrompt] = useState('');
    const [messages, setMessages] = useState([]);
    const [isRunning, setIsRunning] = useState(false);
    const [error, setError] = useState('');
    // ─────────────────────────────────────────────
    // SEAL realtime model switching state
    // ─────────────────────────────────────────────
    const [activeModel, setActiveModel] = useState(null);
    const [modelStatus, setModelStatus] = useState('auto per task');
    const [runtimeEvents, setRuntimeEvents] = useState([]);
    const [activity, setActivity] = useState('');
    const runSidRef = useRef(null);

    const normalizeRole = (role) => {
        if (role === 'files') return 'file_manager';
        return role || 'general';
    };

    const modelInfo = (role) => {
        const models = {
            general: {
                label: 'General',
                icon: Brain,
            },
            vision: {
                label: 'Vision',
                icon: Eye,
            },
            coding: {
                label: 'Coding',
                icon: Code2,
            },
            file_manager: {
                label: 'File Manager',
                icon: Cpu,
            },
        };

        return models[normalizeRole(role)] || models.general;
    };

    const switchModel = (role, name, status = '') => {
        const normalizedRole = normalizeRole(role);

        setActiveModel({
            role: normalizedRole,
            name: name || 'Local model',
        });

        setModelStatus(
            status || `using · ${name || 'local model'}`
        );
    };

    useEffect(() => {
        const eventSource = new EventSource(
            `${import.meta.env.VITE_SEAL_API_URL || 'http://127.0.0.1:8000/api'}/stream`
        );

        eventSource.onmessage = (event) => {
            try {
                const ev = JSON.parse(event.data);

                // Ignore events belonging to another run.
                // We only display runtime events while this page is running.
                if (ev.sid && activeRunRef.current && ev.sid !== activeRunRef.current) {
                    return;
                }

                setRuntimeEvents((current) => [
                    ...current.slice(-30),
                    ev,
                ]);

                switch (ev.evt) {

                    case 'route': {
                        const role = normalizeRole(ev.role);
                        const name = ev.model || 'Local model';

                        switchModel(
                            role,
                            name,
                            `routing → ${name}`
                        );

                        break;
                    }

                    case 'model_start': {
                        const role = normalizeRole(ev.role);
                        const name = ev.model || 'Local model';

                        switchModel(
                            role,
                            name,
                            `using · ${name}`
                        );

                        break;
                    }

                    case 'thinking': {
                        const role = normalizeRole(ev.role);
                        const name = ev.model || activeModel?.name || 'Local model';

                        switchModel(
                            role,
                            name,
                            `thinking · ${name}`
                        );

                        break;
                    }

                    case 'model_done': {
                        const role = normalizeRole(ev.role);
                        const name = ev.model || activeModel?.name || 'Local model';

                        switchModel(
                            role,
                            name,
                            `completed · ${name}`
                        );

                        break;
                    }

                    case 'handoff': {
                        setModelStatus(
                            ev.message || 'model handoff'
                        );

                        if (ev.model || ev.role) {
                            switchModel(
                                ev.role,
                                ev.model || activeModel?.name,
                                ev.message || 'model handoff'
                            );
                        }

                        break;
                    }

                    case 'operation': {
                        setModelStatus(
                            ev.message || 'file operation'
                        );

                        break;
                    }

                    case 'operation_error': {
                        setModelStatus(
                            ev.message || 'operation error'
                        );

                        break;
                    }

                    case 'run.done': {
                        setModelStatus('completed');

                        break;
                    }

                    case 'run.error': {
                        setModelStatus('error');

                        break;
                    }

                    case 'run.cancelled': {
                        setModelStatus('cancelled');

                        break;
                    }

                    default:
                        break;
                }

            } catch (err) {
                console.warn('Invalid SEAL SSE event:', err);
            }
        };

        eventSource.onerror = () => {
            // Do not show an error to the user because the backend
            // can temporarily reconnect.
        };

        return () => {
            eventSource.close();
        };
    }, []);

    useEffect(() => {
        let mounted = true;
        if (!activeChatId) {
            setMessages([]);
            setError('');
            return undefined;
        }

        api.getChat(activeChatId)
            .then((chat) => {
                if (!mounted) return;
                setMessages((chat.messages || []).map((message, index) => ({
                    ...message,
                    id: message.id || `${activeChatId}-${index}`,
                    content: message.content ?? message.text ?? '',
                })));
                setError('');
            })
            .catch((requestError) => {
                if (mounted) setError(requestError.message);
            });

        return () => { mounted = false; };
    }, [activeChatId]);

    // Live runtime events from the existing backend. The visual layout is
    // unchanged; activity is shown through the existing "working" state.
    useEffect(() => {
        const close = api.subscribeEvents((event) => {
            if (!runSidRef.current || event.sid !== runSidRef.current) return;
            setActivity(event.message || event.evt || 'SEAL is working…');
        }, () => { });
        return close;
    }, []);

    const submit = async () => {
        const task = prompt.trim();
        if (!task || isRunning || !backendReady) return;

        setError('');
        setActivity('Preparing request…');
        setIsRunning(true);

        try {
            let chatId = activeChatId;

            if (!chatId) {
                const chat = await api.createChat('New chat');
                chatId = chat.id;
                onSelectChat(chatId);
            }

            const uploaded = selectedFile ? await api.upload(selectedFile) : null;

            setMessages((current) => [
                ...current,
                {
                    id: `local-${Date.now()}`,
                    role: 'user',
                    text: task,
                    content: task,
                    attachments: uploaded
                        ? [{ name: selectedFile.name, path: uploaded.path, isImage: uploaded.is_image }]
                        : [],
                },
            ]);

            setPrompt('');
            setSelectedFile(null);

            const queued = await api.startRun(
                task,
                chatId,
                uploaded ? [uploaded.path] : []
            );
            activeRunRef.current = queued.sid;
            runSidRef.current = queued.sid;
            setActivity('SEAL is working…');

            activeRunRef.current = null;

            const run = await pollRun(queued.sid, (current) => {
                if (current.status === 'running') setActivity('SEAL is working…');
            });

            const answer =
                run.final_answer ||
                run.answer ||
                run.error ||
                (run.status === 'ok' ? 'Task completed.' : 'Task failed.');

            setMessages((current) => [
                ...current,
                {
                    id: `run-${queued.sid}`,
                    role: 'assistant',
                    text: answer,
                    content: answer,
                    model: run.model,
                    attachments: run.artifacts || [],
                },
            ]);

            await onChatsChanged?.();
        } catch (requestError) {
            setError(requestError.message);
        } finally {
            runSidRef.current = null;
            setActivity('');
            setIsRunning(false);
        }
    };

    const cancel = async () => {
        if (!isRunning) return;
        try {
            await api.cancelRun();
            setActivity('Stopping…');
        } catch (requestError) {
            setError(requestError.message);
        }
    };

    return <div className="flex h-screen bg-black font-sans antialiased overflow-hidden selection:bg-blue-500/30">
        <Sidebar
            activePage="Chats"
            onNavigate={onNavigate}
            chats={chats}
            activeChatId={activeChatId}
            onSelectChat={onSelectChat}
            onNewChat={onNewChat}
            currentUser={currentUser}
            onLogout={() => {
                api.logout();
            }}
        />
        <main className="flex-1 bg-black flex flex-col h-screen min-w-0">
            <div className={`flex-1 w-full overflow-y-auto ${messages.length ? 'px-4 py-8' : 'flex items-center justify-center px-4'}`}>
                <div className="max-w-3xl mx-auto w-full">
                    {!messages.length && <div className="flex items-center justify-center gap-1 mb-12"><img src={logo} alt="SEAL Logo" className="w-15 h-15 object-contain" /><span className="text-white font-light tracking-[0.3em] text-3xl">SEAL</span></div>}
                    {currentUser && (
                        <div className="mb-6 flex justify-end">
                            
                        </div>
                    )}
                    {messages.map((message) => <article key={message.id} className={`mb-5 min-w-0 max-w-full overflow-hidden wrap-anywhere rounded-2xl px-5 py-4 text-sm leading-6 whitespace-pre-wrap ${message.role === 'user' ? 'ml-auto w-fit max-w-[85%] bg-blue-600 text-white' : 'mr-auto w-fit max-w-[90%] bg-[#171717] text-gray-200 border border-gray-800'}`}>
                        {message.attachments?.map((file) => <div key={file.name || file.path} className="mb-2 text-xs opacity-75">Attached: {file.name || file.path}</div>)}{message.content ?? message.text}
                        {message.model && <div className="mt-2 text-xs text-gray-500">{message.model}</div>}
                    </article>)}
                    {isRunning && <div className="mr-auto w-full max-w-[90%] rounded-2xl border border-gray-800 bg-[#111] px-4 py-3 text-sm text-gray-400">
                        <div className="mb-2 animate-pulse">{activity || 'SEAL is working…'}</div>

                    </div>}
                </div>
            </div>

            <div className="w-full border-b border-[#1f1f1f] bg-black/80 backdrop-blur">
                <div className="max-w-3xl mx-auto px-4 py-3">

                    <div className="flex items-center justify-between">

                        {/* Left side */}
                        <div className="flex items-center gap-3">

                            <div className="text-xs text-gray-500">
                                MODEL
                            </div>

                            {activeModel ? (
                                <>
                                    <div className="flex items-center gap-2">

                                        {(() => {
                                            const Icon = modelInfo(activeModel.role).icon;

                                            return (
                                                <div className="w-7 h-7 rounded-lg bg-[#151515] border border-[#292929] flex items-center justify-center">
                                                    <Icon
                                                        size={15}
                                                        className="text-blue-400"
                                                    />
                                                </div>
                                            );
                                        })()}

                                        <div className="flex flex-col">

                                            <span className="text-sm text-gray-200 font-medium">
                                                {activeModel.name}
                                            </span>

                                            <span className="text-[11px] text-gray-500">
                                                {modelInfo(activeModel.role).label}
                                            </span>

                                        </div>

                                    </div>

                                    {isRunning && (
                                        <span className="w-2 h-2 rounded-full bg-blue-400 animate-pulse" />
                                    )}
                                </>
                            ) : (
                                <span className="text-sm text-gray-500">
                                    Auto · model selected per task
                                </span>
                            )}

                        </div>

                        {/* Status */}
                        <div className="text-xs text-gray-500 truncate max-w-75">
                            {modelStatus}
                        </div>

                    </div>

                </div>
            </div>

            <div className="w-full max-w-3xl mx-auto px-4 pb-6">
                {error && <p className="mb-3 rounded-lg border border-red-900 bg-red-950/40 px-3 py-2 text-sm text-red-300">{error}</p>}
                {!backendReady && <p className="mb-3 text-center text-xs text-gray-500">Connecting to local SEAL backend…</p>}
                <div className="bg-[#1a1a1a] border border-gray-800 rounded-3xl p-2 pl-4 shadow-2xl">
                    {selectedFile && <div className="flex items-center gap-2 max-w-full rounded-lg border border-gray-700 bg-gray-900 px-3 py-2 text-sm text-gray-300"><span className="truncate">{selectedFile.name}</span><button type="button" onClick={() => setSelectedFile(null)} className="shrink-0 text-gray-400 hover:text-white" aria-label="Remove attachment"><X size={14} /></button></div>}
                    <textarea value={prompt} rows="1" placeholder="Ask anything..." disabled={isRunning || !backendReady} className="w-full min-h-14 max-h-60 resize-none overflow-y-auto bg-transparent text-gray-200 placeholder-gray-500 outline-none text-base leading-6 disabled:opacity-50" onChange={(event) => setPrompt(event.target.value)} onKeyDown={(event) => { if (event.key === 'Enter' && !event.shiftKey) { event.preventDefault(); submit(); } }} />
                    <div className="flex items-center justify-between pb-1"><input ref={fileInputRef} type="file" accept="image/*,.pdf,.doc,.docx,.txt,.md,.csv,.json,.xml,.yaml,.yml,.ini,.toml,.py,.pyw,.ipynb,.js,.jsx,.ts,.tsx,.mjs,.cjs,.java,.kt,.kts,.scala,.c,.h,.cpp,.cc,.cxx,.hpp,.cs,.go,.rs,.php,.rb,.swift,.dart,.r,.sql,.html,.htm,.css,.scss,.sass,.less,.vue,.svelte,.sh,.bash,.zsh,.fish,.bat,.cmd,.ps1" onChange={(event) => { setSelectedFile(event.target.files?.[0] ?? null); event.target.value = ''; }} className="hidden" /><button type="button" onClick={() => fileInputRef.current?.click()} disabled={isRunning || !backendReady} className="p-2 rounded-full text-gray-400 hover:text-gray-200 disabled:opacity-50" aria-label="Attach a file"><Paperclip size={18} /></button><button type="button" onClick={isRunning ? cancel : submit} disabled={(!prompt.trim() && !isRunning) || !backendReady} className="w-9 h-9 rounded-full bg-blue-500 hover:bg-blue-600 disabled:bg-gray-700 flex items-center justify-center text-white" aria-label={isRunning ? 'Stop' : 'Send message'}>{isRunning ? <Square size={16} /> : <ArrowUp size={20} />}</button></div>
                </div>
            </div>
        </main>
    </div>;
}
