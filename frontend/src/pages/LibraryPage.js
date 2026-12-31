import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import axios from 'axios';
import { useAuth } from '../context/AuthContext';

const LibraryPage = () => {
  const { auth, logout } = useAuth();
  const navigate = useNavigate();

  const [loading, setLoading] = useState(true);
  const [documents, setDocuments] = useState([]);
  const [search, setSearch] = useState('');
  const [filteredDocuments, setFilteredDocuments] = useState([]);
  const [sortBy, setSortBy] = useState('created_at_desc');
  const [viewMode, setViewMode] = useState('grid');

  useEffect(() => {
    if (!auth.token) {
      navigate('/login');
      return;
    }
    fetchDocuments();
  }, [auth.token, navigate]);

  const fetchDocuments = async () => {
    try {
      setLoading(true);
      const response = await axios.get('/api/v1/documents', {
        headers: { Authorization: `Bearer ${auth.token}` }
      });
      const docs = response.data;
      setDocuments(docs);
      setFilteredDocuments(docs);
    } catch (error) {
      console.error('Failed to fetch documents:', error);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    const filtered = documents.filter(doc =>
      doc.filename.toLowerCase().includes(search.toLowerCase())
    );

    const sorted = [...filtered].sort((a, b) => {
      if (sortBy === 'name_asc') return a.filename.localeCompare(b.filename);
      if (sortBy === 'name_desc') return b.filename.localeCompare(a.filename);
      if (sortBy === 'size_asc') return a.file_size - b.file_size;
      if (sortBy === 'size_desc') return b.file_size - a.file_size;
      if (sortBy === 'created_at_desc') return new Date(b.created_at) - new Date(a.created_at);
      if (sortBy === 'created_at_asc') return new Date(a.created_at) - new Date(b.created_at);
      return 0;
    });

    setFilteredDocuments(sorted);
  }, [documents, search, sortBy]);

  const handleDelete = async (docId) => {
    if (!window.confirm('Are you sure you want to delete this document?')) return;

    try {
      await axios.delete(`/api/v1/documents/${docId}`, {
        headers: { Authorization: `Bearer ${auth.token}` }
      });
      setDocuments(documents.filter(doc => doc.id !== docId));
      setFilteredDocuments(filteredDocuments.filter(doc => doc.id !== docId));
    } catch (error) {
      console.error('Delete failed:', error);
      alert('Delete failed');
    }
  };

  const formatFileSize = (bytes) => {
    if (bytes === 0) return '0 Bytes';
    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
  };

  if (loading) return <div className="p-4">Loading...</div>;

  return (
    <div className="min-h-screen bg-gray-50">
      <div className="max-w-6xl mx-auto p-4">
        <div className="flex justify-between items-center mb-6">
          <h1 className="text-2xl font-bold">Document Library</h1>
          <div className="flex space-x-2">
            <button
              onClick={() => navigate('/upload')}
              className="btn-primary px-4 py-2 rounded"
            >
              Upload New
            </button>
            <button
              onClick={() => navigate('/chat')}
              className="btn-secondary px-4 py-2 rounded"
            >
              Chat
            </button>
          </div>
        </div>

        <div className="bg-white rounded-lg shadow-md p-6 mb-6">
          <div className="flex flex-col md:flex-row md:justify-between md:items-center mb-4 space-y-3 md:space-y-0">
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search documents..."
              className="w-full md:w-1/3 p-3 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary"
            />
            <div className="flex md:space-x-2 space-y-2 md:space-y-0 w-full md:w-auto">
              <select
                value={sortBy}
                onChange={(e) => setSortBy(e.target.value)}
                className="p-3 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary"
              >
                <option value="created_at_desc">Newest First</option>
                <option value="created_at_asc">Oldest First</option>
                <option value="name_asc">Name A-Z</option>
                <option value="name_desc">Name Z-A</option>
                <option value="size_asc">Size Small to Large</option>
                <option value="size_desc">Size Large to Small</option>
              </select>
              <div className="flex space-x-2">
                <button
                  onClick={() => setViewMode('grid')}
                  className={`px-4 py-2 rounded ${
                    viewMode === 'grid' ? 'btn-primary' : 'btn-secondary'
                  }`}
                >
                  Grid
                </button>
                <button
                  onClick={() => setViewMode('list')}
                  className={`px-4 py-2 rounded ${
                    viewMode === 'list' ? 'btn-primary' : 'btn-secondary'
                  }`}
                >
                  List
                </button>
              </div>
            </div>
          </div>
        </div>

        {filteredDocuments.length === 0 ? (
          <div className="text-center py-12">
            <p className="text-gray-500 text-lg">No documents found</p>
            <p className="text-gray-400 mt-2">Try adjusting your search or filters</p>
          </div>
        ) : (
          <div className={`grid gap-6 ${
            viewMode === 'grid'
              ? 'grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4'
              : 'grid-cols-1'
          }`}>
            {filteredDocuments.map(doc => (
              <div
                key={doc.id}
                className="bg-white rounded-lg shadow-sm overflow-hidden border border-gray-200 hover:shadow-md transition-shadow"
              >
                <div className="p-4">
                  <div className="flex items-center mb-3">
                    <div className="w-12 h-12 bg-primary/10 rounded-lg flex items-center justify-center flex-shrink-0">
                      {doc.filename[0].toUpperCase()}
                    </div>
                    <div className="ml-3 flex-1">
                      <h3 className="font-medium text-lg">{doc.filename}</h3>
                      <p className="text-sm text-gray-600">
                        {doc.mime_type} • {formatFileSize(doc.file_size)}
                      </p>
                      <p className="text-xs text-gray-500 mt-1">
                        {new Date(doc.created_at).toLocaleDateString()}
                      </p>
                    </div>
                  </div>

                  <div className="flex space-x-2 mb-3">
                    <button
                      onClick={() => navigate(`/chat/${doc.id}`)}
                      className="btn-primary flex-1 px-4 py-2 rounded text-sm"
                    >
                      Chat
                    </button>
                    <button
                      onClick={() => handleDelete(doc.id)}
                      className="btn-danger flex-1 px-4 py-2 rounded text-sm"
                    >
                      Delete
                    </button>
                  </div>

                  <div className="text-xs text-gray-500">
                    Status: <span className={`text-${
                      doc.status === 'processed' ? 'green-600' : 'orange-600'
                    }`}>
                      {doc.status}
                    </span>
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};

export default LibraryPage;