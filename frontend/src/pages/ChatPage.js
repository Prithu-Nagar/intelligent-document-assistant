import React, { useState, useEffect, useRef } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import axios from 'axios';
import { useAuth } from '../context/AuthContext';

const ChatPage = () => {
  const { auth, logout } = useAuth();
  const { documentId } = useParams();
  const navigate = useNavigate();

  const [loading, setLoading] = useState(true);
  const [document, setDocument] = useState(null);
  const [conversations, setConversations] = useState([]);
  const [activeConversationId, setActiveConversationId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState('');
  const [isGenerating, setIsGenerating] = useState(false);
  const [currentCitations, setCurrentCitations] = useState([]);
  const messagesEndRef = useRef(null);

  useEffect(() => {
    if (!auth.token) {
      navigate('/login');
      return;
    }

    fetchDocument();
    fetchConversations();
  }, [auth.token, documentId, navigate]);

  const fetchDocument = async () => {
    try {
      const response = await axios.get(`/api/v1/documents/${documentId}`, {
        headers: { Authorization: `Bearer ${auth.token}` }
      });
      setDocument(response.data);
    } catch (error) {
      console.error('Failed to fetch document:', error);
    }
  };

  const fetchConversations = async () => {
    try {
      const response = await axios.get('/api/v1/conversations', {
        headers: { Authorization: `Bearer ${auth.token}` }
      });
      const convs = response.data;
      setConversations(convs);
      if (convs.length > 0 && !activeConversationId) {
        setActiveConversationId(convs[0].id);
        fetchMessages(convs[0].id);
      }
    } catch (error) {
      console.error('Failed to fetch conversations:', error);
    }
  };

  const fetchMessages = async (conversationId) => {
    try {
      setLoading(true);
      const response = await axios.get(`/api/v1/conversations/${conversationId}`, {
        headers: { Authorization: `Bearer ${auth.token}` }
      });
      setMessages(response.data.messages || []);
      setLoading(false);
      // Scroll to bottom
      setTimeout(() => {
        messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
      }, 100);
    } catch (error) {
      console.error('Failed to fetch messages:', error);
      setLoading(false);
    }
  };

  const createConversation = async () => {
    try {
      const response = await axios.post(
        '/api/v1/conversations',
        { document_id: documentId },
        { headers: { Authorization: `Bearer ${auth.token}` } }
      );
      const newConv = response.data;
      setConversations([newConv, ...conversations]);
      setActiveConversationId(newConv.id);
      fetchMessages(newConv.id);
    } catch (error) {
      console.error('Failed to create conversation:', error);
    }
  };

  const sendMessage = async () => {
    if (!input.trim() || isGenerating || !activeConversationId) return;

    const message = input;
    setInput('');
    setIsGenerating(true);

    // Add user message to UI immediately
    setMessages(prev => [...prev, {
      id: Date.now(),
      role: 'user',
      content: message,
      created_at: new Date().toISOString()
    }]);

    try {
      const response = await axios.post(
        `/api/v1/conversations/${activeConversationId}/chat`,
        { message },
        { headers: { Authorization: `Bearer ${auth.token}` } }
      );

      // Add assistant message to UI
      setMessages(prev => [...prev, {
        id: response.data.assistant_message.id,
        role: 'assistant',
        content: response.data.assistant_message.content,
        citations: response.data.assistant_message.citations,
        created_at: response.data.assistant_message.created_at
      }]);

      setCurrentCitations(response.data.assistant_message.citations || []);
    } catch (error) {
      console.error('Failed to send message:', error);
    } finally {
      setIsGenerating(false);
    }
  };

  const sendMessageStream = async () => {
    if (!input.trim() || isGenerating || !activeConversationId) return;

    const message = input;
    setInput('');
    setIsGenerating(true);

    // Add user message
    setMessages(prev => [...prev, {
      id: Date.now(),
      role: 'user',
      content: message,
      created_at: new Date().toISOString()
    }]);

    try {
      const eventSource = new EventSource(
        `/api/v1/conversations/${activeConversationId}/chat/stream?message=${encodeURIComponent(message)}`,
        { withCredentials: true }
      );

      let assistantMessage = {
        id: Date.now() + 1,
        role: 'assistant',
        content: '',
        citations: [],
        created_at: new Date().toISOString()
      };

      setMessages(prev => [...prev, assistantMessage]);
      setCurrentCitations([]);

      eventSource.onmessage = (event) => {
        if (event.data.startsWith('[CITATIONS]')) {
          const citations = JSON.parse(event.data.substring(11));
          setCurrentCitations(citations);
          // Update message with citations
          setMessages(prev =>
            prev.map(msg =>
              msg.id === assistantMessage.id
                ? { ...msg, citations }
                : msg
            )
          );
          return;
        }

        // Append to assistant message
        assistantMessage.content += event.data;
        setMessages(prev =>
          prev.map(msg =>
            msg.id === assistantMessage.id
              ? { ...msg, content: assistantMessage.content }
              : msg
          )
        );
      };

      eventSource.onerror = () => {
        eventSource.close();
        setIsGenerating(false);
      };

      eventSource.addEventListener('close', () => {
        setIsGenerating(false);
      });
    } catch (error) {
      console.error('Failed to send streaming message:', error);
      setIsGenerating(false);
    }
  };

  const renderCitations = () => {
    if (!currentCitations || currentCitations.length === 0) return null;

    return (
      <div className="mt-4 p-4 bg-gray-50 rounded-lg border border-gray-200">
        <h3 className="font-bold mb-2 text-lg">Citations</h3>
        <div className="text-sm">
          {currentCitations.map((cite, index) => (
            <div key={index} className="mb-3">
              <p className="font-medium">[{index + 1}] {cite.document_filename}</p>
              <p className="text-gray-600">{cite.content}</p>
              {cite.score && (
                <p className="text-xs text-gray-500">Relevance: {cite.score.toFixed(3)}</p>
              )}
            </div>
          ))}
        </div>
      </div>
    );
  };

  if (loading) return <div className="p-4">Loading...</div>;

  return (
    <div className="min-h-screen bg-gray-50">
      <div className="max-w-4xl mx-auto p-4">
        <div className="flex justify-between items-center mb-6">
          <h1 className="text-2xl font-bold">Chat with {document?.filename || 'Document'}</h1>
          <div className="flex space-x-2">
            <button
              onClick={createConversation}
              className="btn-primary px-4 py-2 rounded"
              disabled={!document}
            >
              New Conversation
            </button>
            <button
              onClick={() => navigate('/library')}
              className="btn-secondary px-4 py-2 rounded"
            >
              Library
            </button>
          </div>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <div className="lg:col-span-2">
            <div className="space-y-4">
              <div className="flex flex-col space-y-2">
                <h2 className="text-lg font-semibold">Conversations</h2>
                <div className="space-y-2">
                  {conversations.map(conv => (
                    <button
                      key={conv.id}
                      onClick={() => {
                        setActiveConversationId(conv.id);
                        fetchMessages(conv.id);
                        setMessages([]);
                        setCurrentCitations([]);
                      }}
                      className={`w-full text-left px-4 py-2 rounded ${
                        activeConversationId === conv.id ? 'bg-primary text-white' : 'bg-white border border-gray-300'
                      }`}
                    >
                      {conv.title || `Conversation ${conv.id}`}
                      {activeConversationId === conv.id && (
                        <span className="ml-2 text-xs text-gray-200">(active)</span>
                      )}
                    </button>
                  ))}
                  {conversations.length === 0 && (
                    <p className="text-gray-500 text-center py-4">No conversations yet</p>
                  )}
                </div>
              </div>

              <div className="flex h-[600px] flex-col space-y-4">
                <div className="flex-1 overflow-y-auto p-4 bg-white rounded border border-gray-200 space-y-4" ref={messagesEndRef}>
                  {messages.map(msg => (
                    <div
                      key={msg.id}
                      className={`flex max-w-[80%] ${
                        msg.role === 'user'
                          ? 'ml-auto bg-primary text-white'
                          : 'mr-auto bg-gray-100 text-gray-900'
                      } rounded-lg py-3 px-4`}
                    >
                      <p className="whitespace-pre-wrap">{msg.content}</p>
                      {msg.citations && msg.citations.length > 0 && msg.role === 'assistant' && (
                        <div className="mt-2 text-xs text-gray-600">
                          <strong>Citations:</strong> {msg.citations.map((c, i) =>
                            <span key={i} className="inline-block mx-1 bg-gray-300 px-2 py-1 rounded">{i + 1}</span>
                          )}
                        </div>
                      )}
                      <p className="text-xs text-gray-500 mt-1">
                        {new Date(msg.created_at).toLocaleTimeString()}
                      </p>
                    </div>
                  ))}
                  {isGenerating && (
                    <div className="flex items-center p-4 bg-gray-50 rounded-lg">
                      <div className="animate-spin rounded-full h-4 w-4 border-b-2 border-primary mr-3"></div>
                      <span>Generating response...</span>
                    </div>
                  )}
                </div>

                <div className="flex p-4 bg-white rounded border border-gray-200 space-x-3">
                  <textarea
                    value={input}
                    onChange={(e) => setInput(e.target.value)}
                    onKeyDown={(e) => {
                      if (e.key === 'Enter' && !e.shiftKey) {
                        e.preventDefault();
                        sendMessageStream();
                      }
                    }}
                    placeholder="Ask a question about the document..."
                    className="flex-1 min-h-[80px] resize-none p-3 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary"
                    rows={3}
                    disabled={isGenerating}
                  />
                  <button
                    onClick={sendMessageStream}
                    disabled={isGenerating || !input.trim()}
                    className="btn-primary px-6 py-3 rounded"
                  >
                    {isGenerating ? 'Generating...' : 'Send'}
                  </button>
                </div>
              </div>
            </div>
          </div>

          <div className="lg:col-span-1">
            <div className="space-y-4">
              <div className="p-4 bg-white rounded border border-gray-200">
                <h2 className="text-lg font-semibold mb-4">Document Info</h2>
                <div className="space-y-2 text-sm">
                  <div className="flex justify-between">
                    <span>Filename:</span>
                    <span>{document?.filename}</span>
                  </div>
                  <div className="flex justify-between">
                    <span>Size:</span>
                    <span>
                      {(document?.file_size || 0) / 1024 / 1024} MB
                    </span>
                  </div>
                  <div className="flex justify-between">
                    <span>Type:</span>
                    <span>{document?.mime_type}</span>
                  </div>
                  <div className="flex justify-between">
                    <span>Status:</span>
                    <span className={`text-${
                      document?.status === 'processed' ? 'green-600' : 'orange-600'
                    }`}>
                      {document?.status}
                    </span>
                  </div>
                </div>
              </div>

              {renderCitations()}

              <div className="p-4 bg-white rounded border border-gray-200">
                <h2 className="text-lg font-semibold mb-4">Active Conversation</h2>
                {activeConversationId ? (
                  <div className="space-y-2 text-sm">
                    <div className="flex justify-between">
                      <span>ID:</span>
                      <span>{activeConversationId}</span>
                    </div>
                    <div className="flex justify-between">
                      <span>Status:</span>
                      <span className={`text-${
                        conversations.find(c => c.id === activeConversationId)?.is_active ? 'green-600' : 'red-600'
                      }`}>
                        {conversations.find(c => c.id === activeConversationId)?.is_active ? 'Active' : 'Inactive'}
                      </span>
                    </div>
                  </div>
                ) : (
                  <p className="text-gray-500">No active conversation</p>
                )}
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};

export default ChatPage;