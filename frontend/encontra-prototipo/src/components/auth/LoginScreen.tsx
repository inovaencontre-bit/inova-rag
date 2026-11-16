import { useState, type FormEvent } from 'react';
import { Eye, EyeOff, Lock, Mail, ShieldCheck } from 'lucide-react';
import { InovaMark, Logo } from '../brand/Logo';
import { NodesIllustration } from '../brand/NodesIllustration';

type LoginScreenProps = { onLogin: (email: string) => void };

/** Login institucional. Protótipo: aceita qualquer e-mail @ufrj.br preenchido com senha. */
export function LoginScreen({ onLogin }: LoginScreenProps) {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [show, setShow] = useState(false);
  const [error, setError] = useState<{ field: 'email' | 'password'; message: string }>();
  const [loading, setLoading] = useState(false);

  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (!/^[^\s@]+@([a-z0-9-]+\.)*ufrj\.br$/i.test(email.trim())) {
      return setError({ field: 'email', message: 'Use um e-mail institucional da UFRJ (termina em ufrj.br).' });
    }
    if (!password) return setError({ field: 'password', message: 'Digite sua senha.' });
    setError(undefined);
    setLoading(true);
    window.setTimeout(() => onLogin(email.trim()), 600);
  };

  const field = 'flex min-h-11 items-center gap-3 rounded-md border bg-bg-surface px-3 focus-within:outline focus-within:outline-2 focus-within:outline-offset-2 focus-within:outline-focus-ring';

  return (
    <div className="grid min-h-full grid-cols-1 lg:grid-cols-2">
      <section className="flex flex-col bg-bg-sidebar px-12 py-10">
        <Logo tagline />
        <h1 className="mt-16 max-w-xl font-display text-3xl text-text-primary">
          O ponto de encontro entre a pesquisa da UFRJ e quem pode usá-la.
        </h1>
        <p className="mt-4 max-w-lg text-base text-text-secondary">
          Pergunte sobre o portfólio de patentes do seu jeito. O Encontra explica em linguagem simples,
          mostra o status atualizado e cita a fonte oficial.
        </p>
        <div className="mt-10 flex-1">
          <NodesIllustration variant="connected" />
        </div>
        <p className="mt-8 flex items-center gap-3 text-sm text-text-secondary">
          Uma iniciativa <InovaMark />
        </p>
      </section>

      <section className="flex items-center justify-center bg-bg-surface px-6 py-10">
        <form onSubmit={submit} noValidate className="w-full max-w-sm">
          <span className="inline-flex items-center gap-1 rounded-sm bg-citation-bg px-2 py-1 text-xs text-citation-text">
            <ShieldCheck size={12} strokeWidth={1.75} aria-hidden="true" />
            Uso interno
          </span>
          <h2 className="mt-4 text-2xl text-text-primary">Entrar</h2>
          <p className="mt-1 text-sm text-text-secondary">Use seu e-mail institucional da UFRJ.</p>

          <label htmlFor="login-email" className="mt-6 block text-sm font-bold text-text-primary">E-mail institucional</label>
          <div className={`${field} mt-2 ${error?.field === 'email' ? 'border-feedback-danger' : 'border-border-strong'}`}>
            <Mail size={16} strokeWidth={1.75} aria-hidden="true" className="text-text-secondary" />
            <input
              id="login-email"
              type="email"
              autoComplete="username"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="nome@inova.ufrj.br"
              aria-invalid={error?.field === 'email'}
              aria-describedby={error?.field === 'email' ? 'login-error' : undefined}
              className="w-full bg-transparent text-base text-text-primary placeholder:text-text-muted focus-visible:outline-none"
            />
          </div>

          <div className="mt-5 flex items-center justify-between">
            <label htmlFor="login-password" className="text-sm font-bold text-text-primary">Senha</label>
            <a href="#esqueci-senha" className="rounded-sm text-sm font-semibold text-brand-primary underline">
              Esqueci minha senha
            </a>
          </div>
          <div className={`${field} mt-2 ${error?.field === 'password' ? 'border-feedback-danger' : 'border-border-strong'}`}>
            <Lock size={16} strokeWidth={1.75} aria-hidden="true" className="text-text-secondary" />
            <input
              id="login-password"
              type={show ? 'text' : 'password'}
              autoComplete="current-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              aria-invalid={error?.field === 'password'}
              aria-describedby={error?.field === 'password' ? 'login-error' : undefined}
              className="w-full bg-transparent text-base text-text-primary focus-visible:outline-none"
            />
            <button
              type="button"
              onClick={() => setShow((s) => !s)}
              aria-label={show ? 'Ocultar senha' : 'Mostrar senha'}
              aria-pressed={show}
              className="flex h-8 w-8 shrink-0 items-center justify-center rounded-md text-text-secondary hover:bg-bg-subtle"
            >
              {show ? <EyeOff size={16} strokeWidth={1.75} aria-hidden="true" /> : <Eye size={16} strokeWidth={1.75} aria-hidden="true" />}
            </button>
          </div>

          {error && (
            <p id="login-error" role="alert" className="mt-3 text-sm text-feedback-danger">{error.message}</p>
          )}

          <button
            type="submit"
            disabled={loading}
            className="mt-6 flex min-h-11 w-full items-center justify-center rounded-md bg-brand-primary px-4 text-base font-bold text-text-inverse hover:bg-brand-primary-hover disabled:cursor-wait disabled:opacity-80"
          >
            {loading ? 'Entrando…' : 'Entrar'}
          </button>

          <p className="mt-4 text-xs font-normal text-text-muted">
            Acesso restrito à equipe da InovaUFRJ. Problemas para entrar? Fale com o suporte de TI da agência.
          </p>
        </form>
      </section>
    </div>
  );
}
