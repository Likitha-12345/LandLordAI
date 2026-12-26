import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Eye, EyeOff, AlertCircle, CheckCircle2, ShieldCheck } from 'lucide-react';
import Navbar from '../components/Navbar';
import LoadingSpinner from '../components/LoadingSpinner';
import { useAuth } from '../context/AuthContext';

export default function Register() {
  const { register, loading, isMockMode } = useAuth();
  const navigate = useNavigate();

  const [form, setForm] = useState({
    name: '',
    email: '',
    password: '',
    confirmPassword: '',
    acceptedTerms: false,
  });
  const [showPassword, setShowPassword] = useState(false);
  const [showConfirm, setShowConfirm] = useState(false);
  const [errors, setErrors] = useState({});
  const [serverError, setServerError] = useState('');
  const [successMsg, setSuccessMsg] = useState('');

  const handleChange = (field, value) => {
    setForm((prev) => ({ ...prev, [field]: value }));
    if (errors[field]) {
      setErrors((prev) => ({ ...prev, [field]: '' }));
    }
    setServerError('');
  };

  const EMAIL_REGEX =
    /^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)+$/;

  const passwordRules = [
    { label: 'At least 8 characters', ok: form.password.length >= 8 },
    { label: 'One uppercase letter (A-Z)', ok: /[A-Z]/.test(form.password) },
    { label: 'One lowercase letter (a-z)', ok: /[a-z]/.test(form.password) },
    { label: 'One number (0-9)', ok: /\d/.test(form.password) },
    { label: 'One special character (!@#$...)', ok: /[^A-Za-z0-9\s]/.test(form.password) },
    { label: 'No spaces or whitespace', ok: form.password.length > 0 && !/\s/.test(form.password) },
  ];

  const validate = () => {
    const next = {};
    if (!form.name.trim() || form.name.trim().length < 2) {
      next.name = 'Please enter your full name (at least 2 characters).';
    }
    const cleanEmail = form.email.trim();
    if (!cleanEmail) {
      next.email = 'Email address is required.';
    } else if (cleanEmail.length > 254) {
      next.email = 'Email address cannot exceed 254 characters.';
    } else if (/\s/.test(cleanEmail)) {
      next.email = 'Email address cannot contain spaces.';
    } else if ((cleanEmail.match(/@/g) || []).length !== 1 || cleanEmail.includes('..') || !EMAIL_REGEX.test(cleanEmail)) {
      next.email = 'Please enter a valid email address (e.g., user@example.com).';
    }

    if (form.password.length < 8) {
      next.password = 'Password must be at least 8 characters long.';
    } else {
      const pwErrors = [];
      if (form.password.length > 128) pwErrors.push('no more than 128 characters');
      if (/\s/.test(form.password)) pwErrors.push('no spaces');
      if (!/[A-Z]/.test(form.password)) pwErrors.push('one uppercase letter');
      if (!/[a-z]/.test(form.password)) pwErrors.push('one lowercase letter');
      if (!/\d/.test(form.password)) pwErrors.push('one number');
      if (!/[^A-Za-z0-9\s]/.test(form.password)) pwErrors.push('one special character');
      if (form.password && (/^\d+$/.test(form.password) || /^[A-Za-z]+$/.test(form.password))) {
        pwErrors.push('a mix of character types');
      }
      if (pwErrors.length > 0) {
        next.password = `Password must include: ${pwErrors.join(', ')}.`;
      }
    }

    if (form.confirmPassword !== form.password) {
      next.confirmPassword = 'Passwords do not match.';
    }
    if (!form.acceptedTerms) {
      next.acceptedTerms = 'You must accept the terms and privacy notice to continue.';
    }
    setErrors(next);
    return Object.keys(next).length === 0;
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setServerError('');
    setSuccessMsg('');
    if (!validate()) return;

    try {
      await register({
        name: form.name,
        email: form.email,
        password: form.password,
      });
      setSuccessMsg('Account created successfully. Redirecting to login...');
      setTimeout(() => {
        navigate('/login', {
          state: {
            registeredEmail: form.email.trim(),
            message: 'Account created! Sign in with your new credentials.',
          },
        });
      }, 900);
    } catch (err) {
      setServerError(err.message || 'Unable to create your account right now.');
    }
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
              Create your account
            </h1>
            <p className="mt-1.5 text-sm text-slate-600">
              Start reviewing contracts with clear, cited explanations.
            </p>
          </div>

          {isMockMode && (
            <div className="mt-5 rounded-lg border border-blue-200 bg-blue-50/70 px-3.5 py-2.5 text-xs text-blue-900">
              Preview mode is active. Accounts created here are stored in memory for
              the current session only.
            </div>
          )}

          {serverError && (
            <div
              className="mt-5 flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 px-3.5 py-2.5 text-sm text-red-700"
              role="alert"
            >
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{serverError}</span>
            </div>
          )}

          {successMsg && (
            <div
              className="mt-5 flex items-start gap-2 rounded-lg border border-emerald-200 bg-emerald-50 px-3.5 py-2.5 text-sm text-emerald-700"
              role="status"
            >
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{successMsg}</span>
            </div>
          )}

          <form onSubmit={handleSubmit} className="mt-6 space-y-4" noValidate>
            <div>
              <label htmlFor="register-name" className="label-text">
                Full name
              </label>
              <input
                id="register-name"
                type="text"
                autoComplete="name"
                className={`input-field ${errors.name ? 'border-red-400 focus:border-red-500 focus:ring-red-200' : ''}`}
                placeholder="Jordan Patel"
                value={form.name}
                onChange={(e) => handleChange('name', e.target.value)}
              />
              {errors.name && (
                <p className="mt-1 text-xs text-red-600">{errors.name}</p>
              )}
            </div>

            <div>
              <label htmlFor="register-email" className="label-text">
                Email address
              </label>
              <input
                id="register-email"
                type="email"
                autoComplete="email"
                className={`input-field ${errors.email ? 'border-red-400 focus:border-red-500 focus:ring-red-200' : ''}`}
                placeholder="you@company.com"
                value={form.email}
                onChange={(e) => handleChange('email', e.target.value)}
              />
              {errors.email && (
                <p className="mt-1 text-xs text-red-600">{errors.email}</p>
              )}
            </div>

            <div>
              <label htmlFor="register-password" className="label-text">
                Password
              </label>
              <div className="relative">
                <input
                  id="register-password"
                  type={showPassword ? 'text' : 'password'}
                  autoComplete="new-password"
                  className={`input-field pr-10 ${errors.password ? 'border-red-400 focus:border-red-500 focus:ring-red-200' : ''}`}
                  placeholder="Minimum 8 characters"
                  value={form.password}
                  onChange={(e) => handleChange('password', e.target.value)}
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
              {errors.password && (
                <p className="mt-1 text-xs text-red-600">{errors.password}</p>
              )}
              <ul className="mt-2 grid grid-cols-1 gap-1 rounded-lg border border-slate-100 bg-slate-50 px-3 py-2 text-[11px] sm:grid-cols-2">
                {passwordRules.map((rule) => (
                  <li
                    key={rule.label}
                    className={`flex items-center gap-1.5 ${
                      rule.ok ? 'text-emerald-700 font-medium' : 'text-slate-500'
                    }`}
                  >
                    <span
                      className={`h-1.5 w-1.5 shrink-0 rounded-full ${
                        rule.ok ? 'bg-emerald-600' : 'bg-slate-300'
                      }`}
                    />
                    <span>{rule.label}</span>
                  </li>
                ))}
              </ul>
            </div>

            <div>
              <label htmlFor="register-confirm" className="label-text">
                Confirm password
              </label>
              <div className="relative">
                <input
                  id="register-confirm"
                  type={showConfirm ? 'text' : 'password'}
                  autoComplete="new-password"
                  className={`input-field pr-10 ${errors.confirmPassword ? 'border-red-400 focus:border-red-500 focus:ring-red-200' : ''}`}
                  placeholder="Re-enter your password"
                  value={form.confirmPassword}
                  onChange={(e) => handleChange('confirmPassword', e.target.value)}
                />
                <button
                  type="button"
                  onClick={() => setShowConfirm((prev) => !prev)}
                  className="absolute right-2.5 top-1/2 -translate-y-1/2 rounded-md p-1 text-slate-400 hover:text-slate-600"
                  aria-label={showConfirm ? 'Hide password' : 'Show password'}
                >
                  {showConfirm ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              </div>
              {errors.confirmPassword && (
                <p className="mt-1 text-xs text-red-600">{errors.confirmPassword}</p>
              )}
            </div>

            <div className="pt-1">
              <label className="flex items-start gap-2.5 text-xs leading-relaxed text-slate-600">
                <input
                  type="checkbox"
                  checked={form.acceptedTerms}
                  onChange={(e) => handleChange('acceptedTerms', e.target.checked)}
                  className="mt-0.5 h-4 w-4 rounded border-slate-300 text-navy-900 focus:ring-blue-500"
                />
                <span>
                  I agree to the terms of use and acknowledge that ClauseWise explains
                  contract text for informational purposes only and is not legal advice.
                </span>
              </label>
              {errors.acceptedTerms && (
                <p className="mt-1 text-xs text-red-600">{errors.acceptedTerms}</p>
              )}
            </div>

            <button
              type="submit"
              disabled={loading}
              className="btn-primary mt-2 w-full py-2.5"
            >
              {loading && <LoadingSpinner size="xs" className="text-white" />}
              <span>{loading ? 'Creating Account...' : 'Create Account'}</span>
            </button>
          </form>

          <p className="mt-6 text-center text-sm text-slate-600">
            Already have an account?{' '}
            <Link
              to="/login"
              className="font-semibold text-blue-700 hover:text-blue-800 hover:underline"
            >
              Sign in
            </Link>
          </p>
        </div>
      </div>
    </div>
  );
}
