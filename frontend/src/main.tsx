import { QueryClientProvider } from '@tanstack/react-query'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router'
import App from './App'
import { createQueryClient } from './api/queryClient'
import { AuthProvider } from './context/AuthProvider'
import './index.css'
import { registerServiceWorker } from './lib/push'
import { ThemeProvider } from './theme/ThemeProvider'

const queryClient = createQueryClient()

void registerServiceWorker().catch(() => {
  // Push is optional. The app works the same without a service worker.
})

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <ThemeProvider>
      <QueryClientProvider client={queryClient}>
        <BrowserRouter>
          <AuthProvider>
            <App />
          </AuthProvider>
        </BrowserRouter>
      </QueryClientProvider>
    </ThemeProvider>
  </StrictMode>,
)