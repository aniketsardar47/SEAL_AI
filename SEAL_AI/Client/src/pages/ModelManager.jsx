import React, { useEffect, useState } from 'react';
import { Plus, Box, Info, CodeXml, Bot } from 'lucide-react';
import SharedSidebar from './Sidebar';
import { api } from '../api';

const iconForRole = (role) => role === 'vision' ? 'vision' : role === 'coding' ? 'code' : 'general';

const ModelCard = ({ model }) => {
    const renderIcon = () => {
        if (model.icon === 'vision') return <Box size={24} className="text-gray-300" />;
        if (model.icon === 'code') return <CodeXml size={24} className="text-gray-300" />;
        return <Bot size={24} className="text-gray-300" />;
    };
    const isLoaded = model.state === 'Loaded';

    return (
        <div className="bg-[#111111] border border-[#222222] rounded-xl overflow-hidden mb-4">
            <div className="grid grid-cols-12 gap-4 p-4 items-center text-xs font-medium text-gray-500 uppercase tracking-wider border-b border-[#222222]/50">
                <div className="col-span-4 pl-2">Model</div><div className="col-span-2">Type</div><div className="col-span-1 text-center">Size</div><div className="col-span-3 flex items-center gap-1">Specifications</div><div className="col-span-2 text-center">State</div>
            </div>
            <div className="grid grid-cols-12 gap-4 p-4 items-center">
                <div className="col-span-4 flex items-center gap-3 pl-2"><div className="w-8 h-8 rounded bg-[#1a1a1a] flex items-center justify-center border border-[#2a2a2a]">{renderIcon()}</div><span className="text-white font-semibold text-lg">{model.name}</span></div>
                <div className="col-span-2 text-gray-400 text-sm">{model.type}</div>
                <div className="col-span-1 text-center text-gray-400 text-sm">{model.size}</div>
                <div className="col-span-3 flex items-center gap-2 text-gray-400 text-sm"><Info size={16} className="text-gray-500 shrink-0" /><span className="leading-tight">{model.description}</span></div>
                <div className="col-span-2 flex justify-center"><span className={`px-4 py-1.5 rounded-full text-xs font-medium border ${isLoaded ? 'bg-[#0f1f33] text-[#4a9eff] border-[#1e3a5f]' : 'bg-transparent text-gray-400 border-[#333333]'}`}>{model.state}</span></div>
            </div>
        </div>
    );
};

export default function ModelManager({ onNavigate, chats = [], activeChatId, onSelectChat, onNewChat }) {
    const [models, setModels] = useState([]);
    const [error, setError] = useState('');

    useEffect(() => {
        api.status().then((data) => {
            setModels((data.models || []).map((item) => ({
                id: item.role,
                name: item.name,
                type: item.role === 'vision' ? 'Vision / Document' : item.role === 'coding' ? 'Code generation' : 'Language model',
                size: (item.name.match(/(\d+(?:\.\d+)?B)/i)?.[1] || '—'),
                description: item.role === 'vision' ? 'Vision, image and document understanding' : item.role === 'coding' ? 'Code generation, debugging and explanation' : 'General reasoning and text generation',
                state: data.busy ? 'Available' : 'Loaded',
                icon: iconForRole(item.role),
            })));
        }).catch((e) => setError(e.message));
    }, []);

    return (
        <div className="flex h-screen bg-black font-sans antialiased overflow-hidden selection:bg-blue-500/30">
            <SharedSidebar activePage="Model Manager" onNavigate={onNavigate} chats={chats} activeChatId={activeChatId} onSelectChat={onSelectChat} onNewChat={onNewChat} />
            <main className="flex-1 bg-black flex flex-col h-screen overflow-y-auto">
                <div className="max-w-6xl w-full mx-auto px-10 py-10">
                    <header className="mb-10">
                        <div className="flex justify-between items-start">
                            <div><p className="text-xs font-semibold text-gray-500 uppercase tracking-widest mb-2">Local Inference</p><h1 className="text-4xl font-semibold text-white mb-2">Model Manager</h1><p className="text-gray-400 text-sm">Manage the models available to automatic backend routing.</p></div>
                            <button type="button" onClick={() => setError('Models are configured by the local SEAL backend. Edit backend/config.py or environment variables to add a model.')} className="flex items-center gap-2 bg-[#3b82f6] hover:bg-blue-600 text-white px-4 py-2 rounded-lg font-medium text-sm transition-colors"><Plus size={18} /> Add Model</button>
                        </div>
                    </header>
                    {error && <p className="mb-4 rounded-lg border border-red-900 bg-red-950/40 px-3 py-2 text-sm text-red-300">{error}</p>}
                    <div className="bg-[#0a0a0a] border border-[#1a1a1a] rounded-2xl p-6">{models.map((model) => <ModelCard key={model.id} model={model} />)}</div>
                </div>
            </main>
        </div>
    );
};
