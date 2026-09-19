import React, { useState } from 'react';
import { Mail, Lock, Eye, EyeOff, ArrowRight } from 'lucide-react';
import { api } from '../api';
import logo from '../assets/logo.png';

const Login = ({ onLoginSuccess }) => {
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [form, setForm] = useState({
    email: 'admin@mail.com',
    password: 'admin123',
  });

  const handleChange = (event) => {
    const { name, value } = event.target;
    setForm((current) => ({ ...current, [name]: value }));
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    setLoading(true);
    setError('');

    try {
      const response = await api.login(form.email, form.password);
      if (response?.token) {
        onLoginSuccess?.();
      } else {
        setError('Login did not return a valid token.');
      }
    } catch (loginError) {
      setError(loginError.message || 'Login failed. Please try again.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#050505] text-white flex flex-col font-sans relative overflow-hidden">
      <div className="flex-1 flex items-center justify-center px-4 pb-8 z-10">
        <div className="w-full max-w-5xl bg-[#0a0a0a] border border-[#1a1a1a] rounded-3xl overflow-hidden flex flex-col md:flex-row shadow-2xl">
          <div className="w-full md:w-1/2 relative flex flex-col items-center justify-center p-12 overflow-hidden bg-black">
            <div className="absolute inset-0 opacity-20 pointer-events-none">
              <svg className="w-full h-full" viewBox="0 0 500 500" preserveAspectRatio="xMidYMid slice">
                <g fill="none" stroke="white" strokeWidth="0.5">
                  {Array.from({ length: 30 }).map((_, i) => (
                    <path key={i} d={`M-100,${300 + i * 8} C100,${250 + i * 8} 200,${350 + i * 8} 350,${280 + i * 8} S600,${400 + i * 8} 700,${300 + i * 8}`} />
                  ))}
                </g>
              </svg>
            </div>
            <div className="absolute bottom-0 left-0 right-0 h-40 bg-gradient-to-t from-black to-transparent pointer-events-none"></div>

            <div className="relative z-10 flex flex-col items-center text-center mt-20 mb-32">
              <div>
                <img src={logo} alt="SEAL Logo" className="w-30 h-30 object-contain" />
              </div>
              <h1 className="text-4xl font-light tracking-[0.3em] mb-4 ml-2">SEAL</h1>
              <p className="text-gray-300 text-lg mb-6 font-light">Your Private AI Workspace</p>

              <div className="flex items-center gap-4 text-xs font-medium tracking-widest text-gray-500 uppercase">
                <span>Secure</span>
                <span className="w-1 h-1 rounded-full bg-gray-600"></span>
                <span>Local</span>
                <span className="w-1 h-1 rounded-full bg-gray-600"></span>
                <span>Limitless</span>
              </div>
            </div>

            <div className="absolute bottom-8 left-10 z-10 text-gray-400 text-sm font-light leading-relaxed">
              Intelligence<br />
              On Your Terms
              <div className="w-6 h-[1px] bg-gray-600 mt-3"></div>
            </div>
          </div>

          <div className="w-full md:w-1/2 p-10 md:p-14 flex flex-col justify-center bg-[#0a0a0a]">
            <div className="mb-10">
              <div className="flex bg-[#111111] p-1.5 rounded-2xl border border-[#1f1f1f]">
                <button
                  type="button"
                  className="flex-1 py-2.5 text-sm font-medium rounded-xl transition-all bg-[#1f1f1f] text-white shadow-sm"
                >
                  Log In
                </button>
              </div>
            </div>

            <div className="mb-8">
              <h2 className="text-3xl font-semibold mb-2">Welcome Back</h2>
              <p className="text-gray-400 text-sm">Log in to your SEAL account</p>
            </div>

            <form className="space-y-5" onSubmit={handleSubmit}>
              <div className="relative">
                <div className="absolute inset-y-0 left-0 pl-4 flex items-center pointer-events-none">
                  <Mail size={18} className="text-gray-500" />
                </div>
                <input
                  type="email"
                  name="email"
                  value={form.email}
                  onChange={handleChange}
                  placeholder="Email address"
                  className="w-full bg-[#111111] border border-[#1f1f1f] text-white placeholder-gray-500 rounded-xl pl-12 pr-4 py-4 outline-none focus:border-[#3b82f6] transition-colors text-sm"
                  required
                />
              </div>

              <div className="relative">
                <div className="absolute inset-y-0 left-0 pl-4 flex items-center pointer-events-none">
                  <Lock size={18} className="text-gray-500" />
                </div>
                <input
                  type={showPassword ? 'text' : 'password'}
                  name="password"
                  value={form.password}
                  onChange={handleChange}
                  placeholder="Password"
                  className="w-full bg-[#111111] border border-[#1f1f1f] text-white placeholder-gray-500 rounded-xl pl-12 pr-12 py-4 outline-none focus:border-[#3b82f6] transition-colors text-sm"
                  required
                />
                <button
                  type="button"
                  onClick={() => setShowPassword(!showPassword)}
                  className="absolute inset-y-0 right-0 pr-4 flex items-center text-gray-500 hover:text-gray-300 transition-colors"
                >
                  {showPassword ? <EyeOff size={18} /> : <Eye size={18} />}
                </button>
              </div>

              <div className="flex justify-end">
                <a href="#" className="text-sm text-[#3b82f6] hover:text-blue-400 transition-colors">
                  Forgot password?
                </a>
              </div>

              {error ? (
                <div className="rounded-xl border border-red-500/40 bg-red-500/10 px-3 py-2 text-sm text-red-300">
                  {error}
                </div>
              ) : null}

              <button
                type="submit"
                disabled={loading}
                className="w-full bg-[#3b82f6] hover:bg-blue-600 disabled:opacity-60 text-white font-medium py-4 rounded-xl flex items-center justify-center gap-2 transition-colors mt-2"
              >
                {loading ? 'Authenticating...' : 'Log In'}
                <ArrowRight size={18} />
              </button>
            </form>
          </div>
        </div>
      </div>
    </div>
  );
};

export default Login;