import React from 'react';
import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { BrowserRouter } from 'react-router-dom';
import './styles/tokens.css';
import './styles/App.css';
import App from './App.jsx';
import { ToastProvider } from './context/ToastContext.jsx';
import { DetectionProvider } from './context/DetectionContext.jsx';

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <BrowserRouter>
      <ToastProvider>
        <DetectionProvider>
          <App />
        </DetectionProvider>
      </ToastProvider>
    </BrowserRouter>
  </StrictMode>
);
