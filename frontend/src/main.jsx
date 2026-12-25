import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import App from './App'
import { AuthProvider } from './AuthContext'
import ErrorBoundary from './components/ErrorBoundary'
import { installKeyboardSafety } from './lib/keyboard'
import { PrefsProvider } from './PrefsContext'
import { UiProvider } from './UiContext'
import './styles/app.css'

installKeyboardSafety()

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <BrowserRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
      <ErrorBoundary>
        <AuthProvider>
          <PrefsProvider>
            <UiProvider>
              <App />
            </UiProvider>
          </PrefsProvider>
        </AuthProvider>
      </ErrorBoundary>
    </BrowserRouter>
  </StrictMode>,
)
