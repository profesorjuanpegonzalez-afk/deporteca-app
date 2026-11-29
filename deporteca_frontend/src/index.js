    import React from 'react';
    import ReactDOM from 'react-dom/client';
    import './index.css'; // ¡Esta línea es CRUCIAL!
    import { BrowserRouter } from 'react-router-dom';
    import App from './App';
    import reportWebVitals from './reportWebVitals';

    // REACT_APP_DEMO=true: aviso fijo de que los datos son inventados.
    const esDemo = process.env.REACT_APP_DEMO === 'true';

    const root = ReactDOM.createRoot(document.getElementById('root'));
    root.render(
      <React.StrictMode>
        {esDemo && (
          <div role="note" className="bg-amber-100 text-amber-900 text-center text-sm py-1 px-2">
            Versión de demostración: todos los lugares y datos son ficticios.
          </div>
        )}
        <BrowserRouter>
          <App />
        </BrowserRouter>
      </React.StrictMode>
    );

    reportWebVitals();
