import React, { useState } from 'react';
import { Link, useNavigate, useLocation } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import { Eye, EyeOff, AlertCircle, CheckCircle2, ShieldCheck } from 'lucide-react';
import Navbar from '../components/Navbar';
import LoadingSpinner from '../components/LoadingSpinner';
import { useAuth } from '../context/AuthContext';

export default function Login() {
  const { t } = useTranslation();
  const { login, loading, isMockMode } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();

  const redirectPath = location.state?.from || '/dashboard';
  const initialEmail = location.state?.registeredEmail || '';
  const initialSuccess = location.state?.message || '';

  const [email, setEmail] = useState(initialEmail);
  const [password, setPassword] = useState('');
  const [rememberMe, setRememberMe] = useState(false);
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState(initialSuccess);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setSuccess('');

    const cleanEmail = email.trim();
    const emailRegex =
      /^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)+$/;

    if (!cleanEmail || !password) {
      setError('Please enter both your email address and password.');
      return;
    }
    if (/\s/.test(cleanEmail) || !emailRegex.test(cleanEmail)) {
      setError('Please enter a valid email address.');
      return;
    }

    try {
      await login({ email: cleanEmail, password, rememberMe });
      setSuccess('Signed in successfully. Opening dashboard...');
      setTimeout(() => navigate(redirectPath, { replace: true }), 400);
    } catch (err) {
      setError(err.message || 'Sign in failed. Please check your credentials.');
    }
  };

  const fillDemoCredentials = () => {
    setEmail('demo@clausewise.ai');
    setPassword('Password123!');
    setError('');
  };

  return (
    <div className="min-h-screen bg-[#f7f8fa]">
      <Navbar />

      <div className="mx-auto flex max-w-md flex-col justify-center px-4 py-12 sm:px-6 lg:py-16">
        <div className="card p-7 sm:p-8">
          <div className="text-center">
            <div className="mx-auto flex h-11 w-11 items-center justify-center rounded-xl bg-navy-900 text-white shadow-sm">
              <ShieldCheck className="h-5 w-5" />
            </div>
            <h1 className="mt-4 text-2xl font-bold text-navy-900">
              {t('auth.welcomeBack')}
            </h1>
            <p className="mt-1.5 text-sm text-slate-600">
              {t('auth.loginSubtitle')}
            </p>
          </div>

          {isMockMode && (
            <div className="mt-5 rounded-lg border border-blue-200 bg-blue-50/70 px-3.5 py-3 text-xs text-blue-900">
              <div className="flex items-center justify-between gap-2">
                <div>
                  <p className="font-semibold">Preview Mode Credentials</p>
                  <p className="mt-0.5 text-blue-800/90">
                    Email: <code className="font-semibold">demo@clausewise.ai</code>
                    <br />
                    Password: <code className="font-semibold">Password123!</code>
                  </p>
                </div>
                <button
                  type="button"
                  onClick={fillDemoCredentials}
                  className="shrink-0 rounded-md border border-blue-300 bg-white px-2.5 py-1.5 text-[11px] font-semibold text-blue-800 transition-colors hover:bg-blue-50"
                >
                  Auto-fill
                </button>
              </div>
            </div>
          )}

          {error && (
            <div
              className="mt-5 flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 px-3.5 py-2.5 text-sm text-red-700"
              role="alert"
            >
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{error}</span>
            </div>
          )}

          {success && (
            <div
              className="mt-5 flex items-start gap-2 rounded-lg border border-emerald-200 bg-emerald-50 px-3.5 py-2.5 text-sm text-emerald-700"
              role="status"
            >
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{success}</span>
            </div>
          )}

          <form onSubmit={handleSubmit} className="mt-6 space-y-4" noValidate>
            <div>
              <label htmlFor="login-email" className="label-text">
                Email address
              </label>
              <input
                id="login-email"
                type="email"
                autoComplete="email"
                className="input-field"
                placeholder="you@company.com"
                value={email}
                onChange={(e) => {
                  setEmail(e.target.value);
                  setError('');
                }}
              />
            </div>

            <div>
              <label htmlFor="login-password" className="label-text">
                Password
              </label>
              <div className="relative">
                <input
                  id="login-password"
                  type={showPassword ? 'text' : 'password'}
                  autoComplete="current-password"
                  className="input-field pr-10"
                  placeholder="Enter your password"
                  value={password}
                  onChange={(e) => {
                    setPassword(e.target.value);
                    setError('');
                  }}
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((prev) => !prev)}
                  className="absolute right-2.5 top-1/2 -translate-y-1/2 rounded-md p-1 text-slate-400 hover:text-slate-600"
                  aria-label={showPassword ? 'Hide password' : 'Show password'}
                >
                  {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              </div>
            </div>

            <div className="flex items-center justify-between text-xs">
              <label className="flex items-center gap-2 text-slate-600">
                <input
                  type="checkbox"
                  checked={rememberMe}
                  onChange={(e) => setRememberMe(e.target.checked)}
                  className="h-4 w-4 rounded border-slate-300 text-navy-900 focus:ring-blue-500"
                />
                <span>Remember me</span>
              </label>
              <span className="text-slate-400">
                Tokens kept in memory / HttpOnly cookie
              </span>
            </div>

            <button
              type="submit"
              disabled={loading}
              className="btn-primary w-full py-2.5"
            >
              {loading && <LoadingSpinner size="xs" className="text-white" />}
              <span>{loading ? 'Signing in...' : 'Login'}</span>
            </button>
          </form>

          <p className="mt-6 text-center text-sm text-slate-600">
            Don&apos;t have an account?{' '}
            <Link
              to="/register"
              className="font-semibold text-blue-700 hover:text-blue-800 hover:underline"
            >
              Create one
            </Link>
          </p>
        </div>
      </div>
    </div>
  );
}
