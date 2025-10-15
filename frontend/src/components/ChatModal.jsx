import React, { useState, useEffect, useRef } from 'react';
<<<<<<< HEAD
import { fetchPaper, askQuestion, fetchPaperEnhanced, askQuestionEnhanced } from '../services/api';
=======
import { fetchPaper, askQuestion } from '../services/api';
>>>>>>> 06fed87f0ddc2180810feb2b99f1cd40e9b0ebba

export default function ChatModal({ paper, token, onClose }) {
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [paperReady, setPaperReady] = useState(false);
  const [processingPaper, setProcessingPaper] = useState(true);
<<<<<<< HEAD
  const [sourceType, setSourceType] = useState(null);
=======
>>>>>>> 06fed87f0ddc2180810feb2b99f1cd40e9b0ebba
  const messagesEndRef = useRef(null);

  useEffect(() => {
    initializePaper();
  }, []);

  useEffect(() => {
    scrollToBottom();
  }, [messages]);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  const initializePaper = async () => {
    setProcessingPaper(true);
    
    // Try to find PDF URL
    const pdfUrl = paper.url || paper.pdf_url || paper.paper?.url;
    
    if (!pdfUrl) {
      setMessages([{
        role: 'system',
        content: 'Sorry, no PDF URL found for this paper. Unable to process.'
      }]);
      setProcessingPaper(false);
      return;
    }

    try {
<<<<<<< HEAD
      // Use enhanced API with source priority pipeline
      const paperInfo = {
        title: paper.title,
        authors: paper.authors,
        year: paper.year,
        abstract: paper.abstract,
        url: pdfUrl
      };
      
      const result = await fetchPaperEnhanced(pdfUrl, paper.title, paperInfo, token);
      setSourceType(result.source_type);
      setPaperReady(true);
      
      let sourceMsg = '';
      if (result.source_type === 'semantic_scholar_pdf') {
        sourceMsg = '📄 Successfully processed full paper (Semantic Scholar PDF)';
      } else if (result.source_type === 'arxiv_pdf') {
        sourceMsg = '📄 Successfully processed full paper (arXiv PDF)';
      } else if (result.source_type === 'metadata') {
        sourceMsg = '📋 Using paper metadata only (abstract + title). Full text not available.';
      } else {
        sourceMsg = '⚠️ Limited data available. Will use general knowledge when needed.';
      }
      
      setMessages([{
        role: 'assistant',
        content: `${sourceMsg}\n\nI'm ready to answer questions about: "${paper.title}"\n\nWhat would you like to know?`,
        sourceType: result.source_type
      }]);
    } catch (err) {
      console.error('Paper processing error:', err);
=======
      await fetchPaper(pdfUrl, paper.title, token);
      setPaperReady(true);
      setMessages([{
        role: 'assistant',
        content: `I've processed the paper "${paper.title}". Ask me anything about it!`
      }]);
    } catch (err) {
>>>>>>> 06fed87f0ddc2180810feb2b99f1cd40e9b0ebba
      setMessages([{
        role: 'system',
        content: 'Failed to process the paper. The PDF might not be accessible or there was a processing error. You can still try asking questions.'
      }]);
      setPaperReady(true); // Allow asking anyway
    } finally {
      setProcessingPaper(false);
    }
  };

  const handleSendMessage = async (e) => {
    e.preventDefault();
    if (!input.trim() || loading || !paperReady) return;

    const userMessage = input.trim();
    setInput('');
    
    // Add user message
    setMessages(prev => [...prev, { role: 'user', content: userMessage }]);
    setLoading(true);

    try {
      const pdfUrl = paper.url || paper.pdf_url || paper.paper?.url;
<<<<<<< HEAD
      
      // Use enhanced API with confidence and citations
      const paperInfo = {
        title: paper.title,
        authors: paper.authors,
        year: paper.year,
        abstract: paper.abstract,
        url: pdfUrl
      };
      
      const response = await askQuestionEnhanced(pdfUrl, userMessage, paperInfo, token);
      
      // Add assistant response with metadata
      setMessages(prev => [...prev, {
        role: 'assistant',
        content: response.answer,
        confidence: response.confidence,
        confidenceLabel: response.confidence_label,
        sourceType: response.source_type,
        citation: response.citation,
        disclaimer: response.disclaimer
      }]);
    } catch (err) {
      console.error('Question error:', err);
=======
      const response = await askQuestion(pdfUrl, userMessage, token);
      
      // Add assistant response
      setMessages(prev => [...prev, {
        role: 'assistant',
        content: response.answer
      }]);
    } catch (err) {
>>>>>>> 06fed87f0ddc2180810feb2b99f1cd40e9b0ebba
      setMessages(prev => [...prev, {
        role: 'system',
        content: 'Failed to get answer. Please try again.'
      }]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div 
        className="modal"
        onClick={(e) => e.stopPropagation()}
        data-testid="chat-modal"
      >
        {/* Header */}
        <div className="modal-header">
          <div style={{ flex: 1, marginRight: 'var(--spacing-md)' }}>
            <h2 className="modal-title">{paper.title || paper.paper?.title}</h2>
            <p className="modal-subtitle">
              {paper.authors || paper.paper?.authors} {paper.year && `(${paper.year})`}
            </p>
          </div>
          <button
            onClick={onClose}
            className="modal-close"
            data-testid="close-chat-btn"
          >
            <svg style={{ width: '1.5rem', height: '1.5rem' }} fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
            </svg>
          </button>
        </div>

        {/* Messages */}
        <div className="modal-body" data-testid="chat-messages">
          {processingPaper && (
            <div className="processing-indicator">
              <div className="processing-spinner"></div>
              <p>Processing paper PDF...</p>
            </div>
          )}

          <div className="chat-messages">
            {messages.map((message, index) => (
              <div
                key={index}
                className={`chat-message ${
                  message.role === 'user' ? 'chat-message-user' : 'chat-message-assistant'
                }`}
              >
                <div className={`chat-message-content ${message.role === 'system' ? 'chat-message-system' : ''}`}>
                  {message.role === 'assistant' && (
                    <div className="chat-assistant-header">
                      <div className="chat-assistant-avatar">
                        <svg style={{ width: '1rem', height: '1rem', color: 'white' }} fill="none" stroke="currentColor" viewBox="0 0 24 24">
                          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9.663 17h4.673M12 3v1m6.364 1.636l-.707.707M21 12h-1M4 12H3m3.343-5.657l-.707-.707m2.828 9.9a5 5 0 117.072 0l-.548.547A3.374 3.374 0 0014 18.469V19a2 2 0 11-4 0v-.531c0-.895-.356-1.754-.988-2.386l-.548-.547z" />
                        </svg>
                      </div>
                      <span className="chat-assistant-name">AI Assistant</span>
<<<<<<< HEAD
                      
                      {/* Show confidence score if available */}
                      {message.confidence !== undefined && (
                        <div className="confidence-badge" title={message.confidenceLabel || ''}>
                          <svg style={{ width: '0.875rem', height: '0.875rem' }} fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" />
                          </svg>
                          <span>{message.confidence}%</span>
                        </div>
                      )}
                    </div>
                  )}
                  <p style={{ whiteSpace: 'pre-wrap' }}>{message.content}</p>
                  
                  {/* Show disclaimer if present */}
                  {message.disclaimer && (
                    <div className="answer-disclaimer">
                      ⚠️ {message.disclaimer}
                    </div>
                  )}
                  
                  {/* Show source type badge */}
                  {message.sourceType && (
                    <div className="source-badge">
                      {message.sourceType === 'semantic_scholar_pdf' && '📄 Semantic Scholar PDF'}
                      {message.sourceType === 'arxiv_pdf' && '📄 arXiv PDF'}
                      {message.sourceType === 'metadata' && '📋 Metadata Only'}
                      {message.sourceType === 'gemini_reasoning' && '🤖 General Knowledge'}
                    </div>
                  )}
=======
                    </div>
                  )}
                  <p>{message.content}</p>
>>>>>>> 06fed87f0ddc2180810feb2b99f1cd40e9b0ebba
                </div>
              </div>
            ))}

            {loading && (
              <div className="chat-message chat-message-assistant">
                <div className="chat-message-content">
                  <div className="typing-indicator">
                    <div className="typing-dot"></div>
                    <div className="typing-dot"></div>
                    <div className="typing-dot"></div>
                  </div>
                </div>
              </div>
            )}
          </div>
          
          <div ref={messagesEndRef} />
        </div>

        {/* Input */}
        <div className="modal-footer">
          <form onSubmit={handleSendMessage} className="chat-input-container">
            <input
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder={paperReady ? "Ask a question about this paper..." : "Processing paper..."}
              disabled={loading || !paperReady}
              className="chat-input"
              data-testid="chat-input"
            />
            <button
              type="submit"
              disabled={loading || !input.trim() || !paperReady}
              className="btn btn-primary"
              data-testid="send-message-btn"
            >
              {loading ? (
                <div className="spinner-sm"></div>
              ) : (
                <svg style={{ width: '1.25rem', height: '1.25rem' }} fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 19l9 2-9-18-9 18 9-2zm0 0v-8" />
                </svg>
              )}
            </button>
          </form>
        </div>
      </div>
    </div>
  );
}
