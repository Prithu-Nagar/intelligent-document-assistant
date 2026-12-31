import React from 'react';
import { useAuth } from '../context/AuthContext';
import { useTheme } from '../context/ThemeContext';
import { NavLink } from 'react-router-dom';
import { LogOut, Sun, Moon, Upload, List, MessageSquare, User, Menu } from 'lucide-react';
import '../styles/Header.css';

const Header = () => {
  const { auth, logout } = useAuth();
  const { theme, toggleTheme } = useTheme();

  const handleLogout = async () => {
    logout();
    window.location.href = '/login';
  };

  return (
    <header className="header">
      <div className="container mx-auto px-4 flex h-16 items-center justify-between">
        <div className="flex items-center space-x-4">
          <NavLink to="/" className="text-xl font-bold text-primary hover:opacity-80">
            Document Assistant
          </NavLink>
        </div>

        <div className="flex items-center space-x-4">
          <NavLink to="/upload" className="flex items-center space-x-2 hover:opacity-80">
            <Upload className="h-5 w-5" />
            <span>Upload</span>
          </NavLink>
          <NavLink to="/library" className="flex items-center space-x-2 hover:opacity-80">
            <List className="h-5 w-5" />
            <span>Library</span>
          </NavLink>
          {auth.user ? (
            <div className="flex items-center space-x-3">
              <button onClick={toggleTheme} className="hover:opacity-80">
                {theme === 'light' ? <Moon className="h-5 w-5" /> : <Sun className="h-5 w-5" />}
              </button>
              <button onClick={handleLogout} className="hover:opacity-80">
                <LogOut className="h-5 w-5" />
              </button>
              <div className="flex items-center space-x-2">
                <User className="h-5 w-5" />
                <span className="text-sm">{auth.user.email}</span>
              </div>
            </div>
          ) : (
            <>
              <NavLink to="/login" className="flex items-center space-x-2 hover:opacity-80">
                <User className="h-5 w-5" />
                <span>Login</span>
              </NavLink>
              <NavLink to="/register" className="flex items-center space-x-2 hover:opacity-80">
                <User className="h-5 w-5" />
                <span>Register</span>
              </NavLink>
            </>
          )}
        </div>
      </div>
    </header>
  );
};

export default Header;