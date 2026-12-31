import React, { useState, useEffect } from 'react';
import { useNavigate, useLocation } from 'react-router-dom';
import axios from 'axios';
import { useAuth } from '../context/AuthContext';

const UploadPage = () => {
  const { auth, logout } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const from = location.state?.from?.pathname || '/library';

  const [loading, setLoading] = useState(false);
  const [files, setFiles] = useState([]);
  const [selectedFile, setSelectedFile] = useState(null);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [uploadedDocuments, setUploadedDocuments] = useState([]);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (!auth.token) {
      navigate('/login', { state: { from: location.pathname } });
      return;
    }
    fetchDocuments();
  }, [auth.token, navigate, location.pathname]);

  const fetchDocuments = async () => {
    try {
      const response = await axios.get('/api/v1/documents', {
        headers: { Authorization: `Bearer ${auth.token}` }
      });
      setUploadedDocuments(response.data);
    } catch (error) {
      console.error('Failed to fetch documents:', error);
    }
  };

  const handleFileChange = (e) => {
    const fileList = e.target.files;
    if (fileList.length > 0) {
      setFiles(Array.from(fileList));
      setSelectedFile(fileList[0]);
    }
  };

  const handleUpload = async (e) => {
    e.preventDefault();
    if (!selectedFile) return;

    setLoading(true);
    setError(null);
    setUploadProgress(0);

    const formData = new FormData();
    formData.append('file', selectedFile);

    try {
      const xhr = new XMLHttpRequest();
      xhr.open('POST', '/api/v1/documents/upload');
      xhr.setRequestHeader('Authorization', `Bearer ${auth.token}`);

      xhr.upload.onprogress = (event) => {
        if (event.lengthComputable) {
          const percent = Math.round((event.loaded / event.total) * 100);
          setUploadProgress(percent);
        }
      };

      xhr.onload = () => {
        if (xhr.status === 200) {
          const doc = JSON.parse(xhr.responseText);
          setUploadedDocuments([doc, ...uploadedDocuments]);
          setSelectedFile(null);
          setFiles([]);
          setUploadProgress(0);
          document.querySelector('input[type="file"]').value = '';
        } else {
          setError('Upload failed');
        }
        setLoading(false);
      };

      xhr.onerror = () => {
        setError('Upload failed');
        setLoading(false);
      };

      xhr.send(formData);
    } catch (error) {
      console.error('Upload error:', error);
      setError('Upload failed');
      setLoading(false);
    }
  };

  const handleDelete = async (docId) => {
    if (!window.confirm('Are you sure you want to delete this document?')) return;

    try {
      await axios.delete(`/api/v1/documents/${docId}`, {
        headers: { Authorization: `Bearer ${auth.token}` }
      });
      setUploadedDocuments(uploadedDocuments.filter(doc => doc.id !== docId));
    } catch (error) {
      console.error('Delete failed:', error);
      setError('Delete failed');
    }
  };

  if (loading && uploadProgress === 0) {
    return <div className="p-4">Loading...</div>;
  }

  return (
    <div className="min-h-screen bg-gray-50">
      <div className="max-w-3xl mx-auto p-4">
        <div className="flex justify-between items-center mb-6">
          <h1 className="text-2xl font-bold">Upload Documents</h1>
          <button
            onClick={() => navigate(from)}
            className="btn-secondary px-4 py-2 rounded"
          >
            Back
          </button>
        </div>

        {error && (
          <div className="mb-4 p-4 bg-red-50 border border-red-200 rounded">
            <p className="text-red-600">{error}</p>
          </div>
        )}

        <div className="bg-white rounded-lg shadow-md p-6 mb-6">
          <form onSubmit={handleUpload} className="space-y-4">
            <div>
              <label htmlFor="file-upload" className="block text-sm font-medium mb-2">
                Select Document
              </label>
              <input
                id="file-upload"
                type="file"
                onChange={handleFileChange}
                className="block w-full text-sm text-gray-500 file:mr-4 file:py-2 file:px-4 file:rounded file:border-0 file:text-sm file:font-semibold file:bg-primary file:text-white hover:file:bg-primary/90"
                accept=".pdf,.docx,.txt,.md"
              />
              {selectedFile && (
                <div className="mt-2 text-sm text-gray-600">
                  {selectedFile.name} ({Math.round(selectedFile.size / 1024)} KB)
                </div>
              )}
            </div>

            <div>
              <button
                type="submit"
                disabled={loading || !selectedFile}
                className="btn-primary w-full py-3 rounded"
              >
                {uploadProgress > 0 ? `Uploading... ${uploadProgress}%` : 'Upload Document'}
              </button>
            </div>
          </form>
        </div>

        <div className="bg-white rounded-lg shadow-md p-6">
          <h2 className="text-xl font-bold mb-4">Uploaded Documents</h2>
          {uploadedDocuments.length === 0 ? (
            <p className="text-gray-500 text-center py-8">No documents uploaded yet</p>
          ) : (
            <div className="space-y-4">
              {uploadedDocuments.map(doc => (
                <div key={doc.id} className="p-4 border border-gray-200 rounded">
                  <div className="flex justify-between items-start">
                    <div>
                      <h3 className="font-medium">{doc.filename}</h3>
                      <p className="text-sm text-gray-600">
                        {Math.round(doc.file_size / 1024)} KB • {doc.mime_type}
                      </p>
                    </div>
                    <div className="space-x-2">
                      <button
                        onClick={() => navigate(`/chat/${doc.id}`)}
                        className="btn-primary px-4 py-2 rounded text-sm"
                      >
                        Chat
                      </button>
                      <button
                        onClick={() => handleDelete(doc.id)}
                        className="btn-danger px-4 py-2 rounded text-sm"
                      >
                        Delete
                      </button>
                    </div>
                  </div>
                  <div className="mt-2 text-xs text-gray-500">
                    Status: <span className={`text-${
                      doc.status === 'processed' ? 'green-600' : 'orange-600'
                    }`}>{doc.status}</span>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

export default UploadPage;