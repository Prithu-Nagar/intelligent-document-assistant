import React, { useState, useEffect } from 'react';
import { BrowserRouter as Router, Routes, Route, Navigate } from 'react-router-dom';
import axios from 'axios';
import UploadPage from './pages/UploadPage';
import LibraryPage from './pages/LibraryPage';
import ChatPage from './pages/ChatPage';
import LoginPage from './pages/LoginPage';
import RegisterPage from './pages/RegisterPage';
import Header from './components/Header';
import { ThemeProvider } from './context/ThemeContext';
import { AuthContext } from './context/AuthContext';
import './App.css';

const API_BASE_URL = 'http://localhost:8000/api/v1';

function App() {
  const [auth, setAuth] = useState({
    token: localStorage.getItem('token') || null,
    user: JSON.parse(localStorage.getItem('user')) || null,
    loading: true
  });

  useEffect(() => {
    const token = localStorage.getItem('token');
    if (token) {
      // Verify token and get user info
      axios.get(`${API_BASE_URL}/auth/me`, {
        headers: { Authorization: `Bearer ${token}` }
      })
      .then(response => {
        setAuth({ ...auth, token, user: response.data, loading: false });
      })
      .catch(() => {
        localStorage.removeItem('token');
        localStorage.removeItem('user');
        setAuth({ ...auth, token: null, user: null, loading: false });
      });
    } else {
      setAuth({ ...auth, loading: false });
    }
  }, []);

  const login = (token, user) => {
    localStorage.setItem('token', token);
    localStorage.setItem('user', JSON.stringify(user));
    setAuth({ token, user, loading: false });
  };

  const logout = () => {
    localStorage.removeItem('token');
    localStorage.removeItem('user');
    setAuth({ token: null, user: null, loading: false });
  };

  if (auth.loading) return <div>Loading...</div>;

  return (
    <AuthContext.Provider value={{ auth, login, logout }}>
      <ThemeProvider>
        <Router>
          <Header />
          <div className="container mx-auto px-4 py-8">
            <Routes>
              <Route path="/login" element={<LoginPage />} />
              <Route path="/register" element={<RegisterPage />} />
              <Route path="/upload" element={auth.auth ? <UploadPage /> : <Navigate to="/login" replace />} />
              <Route path="/library" element={auth.auth ? <LibraryPage /> : <Navigate to="/login" replace />} />
              <Route path="/chat/:documentId" element={auth.auth ? <ChatPage /> : <Navigate to="/login" replace />} />
              <Route path="/" element={auth.auth ? <LibraryPage /> : <Navigate to="/login" replace />} />
            </Routes>
          </div>
        </Router>
      </ThemeProvider>
    </AuthContext.Provider>
  );
}

export default App;