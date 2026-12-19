import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import OperationalApp from './OperationalApp.jsx';
import './operational.css';

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <OperationalApp />
  </StrictMode>,
);
