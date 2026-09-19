import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Search, Mail, FileText, Eye } from 'lucide-react';
import Sidebar from './Sidebar';
import { api } from '../api';

const formatSize = (bytes) => {
    if (!Number.isFinite(bytes)) return '—';
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
};

const KnowledgeBase = ({ onNavigate, chats = [], activeChatId, onSelectChat, onNewChat }) => {
    const fileInputRef = useRef(null);
    const [documents, setDocuments] = useState([]);
    const [query, setQuery] = useState('');
    const [hits, setHits] = useState([]);
    const [error, setError] = useState('');
    const [busy, setBusy] = useState(false);

    const loadDocuments = async () => {
        try {
            const names = await api.listKnowledgeDocuments();
            const metadata = JSON.parse(localStorage.getItem('seal.kb.metadata') || '{}');
            setDocuments(names.map((name, index) => ({
                id: `${name}-${index}`,
                name,
                size: metadata[name]?.size || '—',
                added: metadata[name]?.added || 'Available',
                status: 'Indexed',
            })));
        } catch (requestError) {
            setError(requestError.message);
        }
    };

    useEffect(() => { loadDocuments(); }, []);

    useEffect(() => {
        const timer = setTimeout(async () => {
            if (!query.trim()) {
                setHits([]);
                return;
            }
            try {
                const result = await api.searchKnowledgeDocuments(query);
                setHits(result.hits || []);
            } catch (requestError) {
                setError(requestError.message);
            }
        }, 250);
        return () => clearTimeout(timer);
    }, [query]);

    const visibleDocuments = useMemo(() => {
        if (!query.trim()) return documents;
        const q = query.toLowerCase();
        return documents.filter((doc) => doc.name.toLowerCase().includes(q));
    }, [documents, query]);

    const handleDocumentsSelected = async (event) => {
        const selected = Array.from(event.target.files ?? []);
        event.target.value = '';
        if (!selected.length) return;

        setBusy(true);
        setError('');
        try {
            const result = await api.addKnowledgeDocuments(selected);
            const metadata = JSON.parse(localStorage.getItem('seal.kb.metadata') || '{}');
            const now = new Date().toLocaleString();
            selected.forEach((file) => {
                metadata[file.name] = { size: formatSize(file.size), added: now };
            });
            localStorage.setItem('seal.kb.metadata', JSON.stringify(metadata));

            if (!result.added?.length) {
                setError('No selected documents were accepted by the backend.');
            }
            await loadDocuments();
        } catch (requestError) {
            setError(requestError.message);
        } finally {
            setBusy(false);
        }
    };

    const viewDocument = async (doc) => {
        try {
            const result = await api.searchKnowledgeDocuments(doc.name, 1);
            const hit = result.hits?.[0];
            if (hit?.text) {
                window.alert(`${doc.name}\n\n${hit.text}`);
            } else {
                window.alert(`${doc.name}\n\nThe document is indexed and available in the local knowledge directory.`);
            }
        } catch (requestError) {
            setError(requestError.message);
        }
    };

    return (
        <div className="flex h-screen bg-black font-sans antialiased overflow-hidden selection:bg-blue-500/30">
            <Sidebar activePage="Knowledge Base" onNavigate={onNavigate} chats={chats} activeChatId={activeChatId} onSelectChat={onSelectChat} onNewChat={onNewChat} />
            <main className="flex-1 bg-black flex flex-col h-screen overflow-y-auto">
                <div className="max-w-6xl w-full mx-auto px-10 py-10">
                    <header className="mb-10 flex justify-between items-start">
                        <div>
                            <p className="text-xs font-semibold text-[#3b82f6] uppercase tracking-widest mb-2">Secure Storage</p>
                            <h1 className="text-4xl font-semibold text-white mb-2">Knowledge Base</h1>
                            <p className="text-gray-400 text-sm">Documents available to the private retrieval layer.</p>
                        </div>
                        <input ref={fileInputRef} type="file" multiple onChange={handleDocumentsSelected} className="hidden" />
                        <button type="button" onClick={() => fileInputRef.current?.click()} disabled={busy} className="flex items-center gap-2 bg-[#3b82f6] hover:bg-blue-600 text-white px-5 py-2.5 rounded-lg font-medium text-sm transition-colors disabled:opacity-50">
                            <Mail size={18} /> Add Documents
                        </button>
                    </header>

                    <div className="relative mb-6">
                        <div className="absolute inset-y-0 left-0 pl-4 flex items-center pointer-events-none"><Search size={20} className="text-gray-500" /></div>
                        <input value={query} onChange={(e) => setQuery(e.target.value)} type="text" placeholder="Search documents" className="w-full bg-[#111111] border border-[#222222] text-white placeholder-gray-500 rounded-xl pl-12 pr-4 py-3.5 outline-none focus:border-[#3b82f6]/50 transition-colors text-sm" />
                    </div>

                    {error && <p className="mb-4 rounded-lg border border-red-900 bg-red-950/40 px-3 py-2 text-sm text-red-300">{error}</p>}

                    <div className="bg-[#111111] border border-[#222222] rounded-xl overflow-hidden">
                        <div className="grid grid-cols-[minmax(0,2fr)_minmax(80px,0.8fr)_minmax(110px,1fr)_auto_40px] gap-4 p-5 items-center text-xs font-semibold text-gray-400 uppercase tracking-wider border-b border-[#222222]">
                            <div className="min-w-0 pl-2">Document</div><div>Size</div><div>Added</div><div>Status</div><div></div>
                        </div>
                        <div className="flex flex-col">
                            {visibleDocuments.map((doc) => (
                                <div key={doc.id} className="grid grid-cols-[minmax(0,2fr)_minmax(80px,0.8fr)_minmax(110px,1fr)_auto_40px] gap-4 p-4 items-center border-b border-[#222222]/50 last:border-b-0 hover:bg-[#1a1a1a] transition-colors">
                                    <div className="min-w-0 flex items-center gap-3 pl-2"><div className="w-8 h-8 rounded bg-[#1a1a1a] flex items-center justify-center border border-[#2a2a2a]"><FileText size={16} className="text-gray-400" /></div><span className="text-gray-200 text-sm font-medium truncate">{doc.name}</span></div>
                                    <div className="text-gray-400 text-sm">{doc.size}</div>
                                    <div className="text-gray-400 text-sm">{doc.added}</div>
                                    <div className="flex items-center"><span className="flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-medium bg-[#0f1f33] text-[#4a9eff] border border-[#1e3a5f]"><span className="w-1.5 h-1.5 rounded-full bg-[#4a9eff]"></span>{doc.status}</span></div>
                                    <div className="flex justify-end"><button type="button" onClick={() => viewDocument(doc)} aria-label={`View ${doc.name}`} className="p-1.5 rounded-full hover:bg-[#2a2a2a] text-gray-400 hover:text-white transition-colors"><Eye size={18} /></button></div>
                                </div>
                            ))}
                        </div>
                    </div>

                    {query.trim() && hits.length > 0 && (
                        <div className="mt-4 bg-[#111111] border border-[#222222] rounded-xl p-5">
                            <p className="text-xs uppercase tracking-wider text-gray-500 mb-3">Matches</p>
                            {hits.map((hit, index) => <div key={`${hit.doc}-${index}`} className="mb-3 last:mb-0"><div className="text-sm text-gray-200">{hit.doc}</div><div className="text-xs text-gray-500 mt-1 whitespace-pre-wrap">{hit.text}</div></div>)}
                        </div>
                    )}
                </div>
            </main>
        </div>
    );
};

export default KnowledgeBase;
