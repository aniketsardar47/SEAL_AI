import { useEffect, useState } from 'react';
import { api } from './api';
import Login from './pages/Login.jsx';
import Home from './pages/Home';
import KnowledgeBase from './pages/KnowledgeBase.jsx';
import ModelManager from './pages/ModelManager.jsx';

export default function App() {
  const [currentPage, setCurrentPage] = useState('Home');
  const [isAuthenticated, setIsAuthenticated] = useState(Boolean(localStorage.getItem('seal.token')));
  const [currentUser, setCurrentUser] = useState(() => {
    const raw = localStorage.getItem('seal.user');
    if (!raw) return null;
    try {
      return JSON.parse(raw);
    } catch {
      return null;
    }
  });
  const [chats, setChats] = useState([]);
  const [activeChatId, setActiveChatId] = useState(null);
  const [backendReady, setBackendReady] = useState(false);
  const isAdmin = currentUser?.role === 'admin';

  const refreshChats = async () => {
    try {
      const items = await api.listChats();
      setChats(items);
      return items;
    } catch (error) {
      console.warn('Unable to load chats:', error.message);
      return [];
    }
  };

  useEffect(() => {
    const syncAuth = () => {
      const raw = localStorage.getItem('seal.user');
      setCurrentUser(raw ? JSON.parse(raw) : null);
      setIsAuthenticated(Boolean(localStorage.getItem('seal.token')));
    };
    syncAuth();
    window.addEventListener('seal-auth-changed', syncAuth);
    return () => window.removeEventListener('seal-auth-changed', syncAuth);
  }, []);

  useEffect(() => {
    if (!isAuthenticated) return;

    let mounted = true;

    const initialize = async () => {
      try {
        await api.health();
        if (!mounted) return;
        setBackendReady(true);
        const items = await refreshChats();

        // Restore the last selected conversation when possible.
        const saved = localStorage.getItem('seal.activeChatId');
        if (saved && items.some((chat) => chat.id === saved)) {
          setActiveChatId(saved);
        }
      } catch (error) {
        console.warn('SEAL backend is not ready:', error.message);
        if (mounted) setBackendReady(false);
      }
    };

    initialize();
    return () => { mounted = false; };
  }, [isAuthenticated]);

  useEffect(() => {
    if (activeChatId) localStorage.setItem('seal.activeChatId', activeChatId);
    else localStorage.removeItem('seal.activeChatId');
  }, [activeChatId]);

  useEffect(() => {
    if (!isAdmin && (currentPage === 'KnowledgeBase' || currentPage === 'ModelManager')) {
      setCurrentPage('Home');
    }
  }, [currentPage, isAdmin]);

  const handleNavigate = (destination) => {
    if (!isAdmin && (destination === 'Knowledge Base' || destination === 'Model Manager')) {
      setCurrentPage('Home');
      return;
    }

    const pageByNavigation = {
      Home: 'Home',
      'Knowledge Base': 'KnowledgeBase',
      'Model Manager': 'ModelManager',
    };
    setCurrentPage(pageByNavigation[destination] ?? 'Home');
  };

  const selectChat = (id) => {
    setActiveChatId(id || null);
    setCurrentPage('Home');
  };

  // This intentionally does not create a server chat yet. A new empty chat is
  // created on the first message, avoiding empty chats in persistent storage.
  const startNewChat = () => {
    setActiveChatId(null);
    setCurrentPage('Home');
  };

  const commonProps = {
    onNavigate: handleNavigate,
    chats,
    activeChatId,
    onSelectChat: selectChat,
    onNewChat: startNewChat,
    onChatsChanged: refreshChats,
    currentUser,
  };

  if (!isAuthenticated) {
    return <Login onLoginSuccess={() => {
      const raw = localStorage.getItem('seal.user');
      setCurrentUser(raw ? JSON.parse(raw) : null);
      localStorage.setItem('seal.authChangedAt', String(Date.now()));
      window.dispatchEvent(new Event('seal-auth-changed'));
      setIsAuthenticated(true);
    }} />;
  }

  if (!backendReady) {
    // Keep the existing UI shell; this only gives the user a useful status
    // while Electron finishes starting the backend.
    return <Home {...commonProps} backendReady={false} />;
  }

  switch (currentPage) {
    case 'KnowledgeBase':
      return <KnowledgeBase {...commonProps} />;
    case 'ModelManager':
      return <ModelManager {...commonProps} />;
    default:
      return <Home {...commonProps} backendReady={true} />;
  }
}
