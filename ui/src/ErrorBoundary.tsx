import { Component, ReactNode } from 'react';

interface Props { children: ReactNode; fallback?: ReactNode; }
interface State { error: Error | null; }

export class ErrorBoundary extends Component<Props, State> {
  state: State = { error: null };

  static getDerivedStateFromError(error: Error): State {
    return { error };
  }

  componentDidCatch(error: Error, info: { componentStack: string }) {
    console.error('[ALPHA Error Boundary]', error, info);
  }

  render() {
    if (this.state.error) {
      return this.props.fallback ?? (
        <div className="error-boundary">
          <div className="error-boundary-icon">⚠</div>
          <h3>שגיאה בטעינת הרכיב</h3>
          <p>{this.state.error.message}</p>
          <button className="ops-secondary" onClick={() => this.setState({ error: null })}>
            נסה שנית
          </button>
        </div>
      );
    }
    return this.props.children;
  }
}
