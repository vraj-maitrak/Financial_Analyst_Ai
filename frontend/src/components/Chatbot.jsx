import React, { useState, useRef, useEffect } from 'react';
import { chatWithAI } from '../api';

/**
 * Chatbot — Premium AI Financial Analyst Chat
 * Violet accent • Rounded bubbles • Structured responses • Chat Memory Indicators
 */

// Memory context pill shown above the input box
function MemoryPill({ label, value, onClear }) {
    if (!label && !value) return null;
    return (
        <div className="cb-memory-pill">
            <span className="cb-memory-icon">🧠</span>
            <span className="cb-memory-text">
                Context: <strong>{label || 'last topic'}</strong>
                {value ? ` = ${value}` : ''}
            </span>
            <button className="cb-memory-clear" onClick={onClear} title="Clear memory context">✕</button>
        </div>
    );
}

function Chatbot({ analysisData, sessionId }) {
    const [messages, setMessages] = useState([]);
    const [input, setInput] = useState('');
    const [loading, setLoading] = useState(false);
    const [isExpanded, setIsExpanded] = useState(false);
    const [suggestedQuestions, setSuggestedQuestions] = useState([]);
    const [memoryContext, setMemoryContext] = useState(null);
    const [memoryDismissed, setMemoryDismissed] = useState(false);
    const [showQaPills, setShowQaPills] = useState(true);
    const messagesEndRef = useRef(null);

    // Chart quick-action prompts
    const CHART_PROMPTS = [
        { icon: '📊', label: 'Revenue by category', q: 'Show me a chart of revenue by category' },
        { icon: '📈', label: 'Monthly trend',       q: 'Show me the monthly revenue trend as a chart' },
        { icon: '🍔', label: 'Top 5 products',      q: 'Chart the top 5 products by revenue' },
        { icon: '💰', label: 'Profit breakdown',    q: 'Show profit breakdown as a chart' },
        { icon: '🗺️', label: 'Region chart',      q: 'Chart revenue by region or location' },
    ];

    const scrollToBottom = () => {
        messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
    };

    useEffect(() => {
        if (isExpanded) scrollToBottom();
    }, [messages, isExpanded, loading]);

    const handleSend = async (messageText) => {
        const textToSend = messageText || input.trim();
        if (!textToSend || loading) return;
        if (!messageText) setInput('');

        setMessages(prev => [...prev, { role: 'user', content: textToSend }]);
        setLoading(true);
        setSuggestedQuestions([]);

        try {
            const data = await chatWithAI(textToSend, analysisData, sessionId);
            setMessages(prev => [...prev, {
                role: 'assistant',
                content: data,
                isStructured: true,
                isFollowUp: data.follow_up === true,
            }]);
            if (data.suggested_questions) {
                setSuggestedQuestions(data.suggested_questions);
            }
            // Update memory pill from response
            if (data.message || data.response) {
                const responseText = data.response || data.message || '';
                // Extract metric from bold **Value** pattern
                const boldMatch = responseText.match(/\*\*([^*]+)\*\*/);
                if (boldMatch && !memoryDismissed) {
                    setMemoryContext({ label: boldMatch[1], value: null });
                }
            }
        } catch (error) {
            setMessages(prev => [...prev, {
                role: 'assistant',
                content: 'I apologize, but I encountered an error. Please try again.',
                isStructured: false
            }]);
        } finally {
            setLoading(false);
        }
    };

    const handleKeyPress = (e) => {
        if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault();
            handleSend();
        }
    };

    /* ── Format bold **text** and *italic* markers ── */
    const formatMessage = (text) => {
        if (!text || typeof text !== 'string') return text;
        const parts = text.split(/(\*\*.*?\*\*|\*.*?\*)/g);
        return parts.map((part, i) => {
            if (part.startsWith('**') && part.endsWith('**'))
                return <span key={i} className="highlight-metric">{part.slice(2, -2)}</span>;
            if (part.startsWith('*') && part.endsWith('*') && part.length > 2)
                return <em key={i} style={{ color: 'var(--text-muted)' }}>{part.slice(1, -1)}</em>;
            return part;
        });
    };

    /* ── Format multi-line / bullet content ── */
    const formatMultiline = (text) => {
        if (!text || typeof text !== 'string') return text;
        const lines = text.split(/\n|(?=\s*[-•]\s)/g).filter(l => l.trim());
        if (lines.length <= 1) {
            return <div style={{ lineHeight: '1.65' }}>{formatMessage(text)}</div>;
        }
        return (
            <div className="chatbot-multiline">
                {lines.map((line, i) => {
                    const trimmed = line.trim();
                    const isBullet = /^[-•]/.test(trimmed);
                    const cleanLine = isBullet ? trimmed.replace(/^[-•]\s*/, '') : trimmed;
                    return (
                        <div key={i} className={isBullet ? 'chatbot-bullet' : 'chatbot-line'}>
                            {formatMessage(cleanLine)}
                        </div>
                    );
                })}
            </div>
        );
    };

    /* ── Inline Chat Chart ── */
    const renderChatChart = (chartData) => {
        if (!chartData || !chartData.items || chartData.items.length === 0) return null;
        const COLORS = ['#7c3aed', '#2563eb', '#16a34a', '#ea580c', '#dc2626', '#8b5cf6'];
        const maxVal = Math.max(...chartData.items.map(i => i.value));
        return (
            <div className="chat-chart">
                <div className="chat-chart-title">{chartData.title}</div>
                <div className="chat-chart-bars">
                    {chartData.items.map((item, i) => {
                        const pct = maxVal > 0 ? (item.value / maxVal) * 100 : 0;
                        return (
                            <div key={i} className="chat-chart-row">
                                <div className="chat-chart-label" title={item.label}>{item.label}</div>
                                <div className="chat-chart-bar-track">
                                    <div className="chat-chart-bar-fill"
                                        style={{ width: `${pct}%`, background: COLORS[i % COLORS.length], animationDelay: `${i * 80}ms` }}
                                    />
                                </div>
                                <div className="chat-chart-value">
                                    {item.value >= 1000 ? `₹${(item.value/1000).toFixed(1)}K` : `₹${item.value.toFixed(0)}`}
                                    {item.percentage != null && <span className="chat-chart-pct"> ({item.percentage}%)</span>}
                                </div>
                            </div>
                        );
                    })}
                </div>
                {chartData.total && (
                    <div className="chat-chart-total">
                        Total: ₹{chartData.total >= 1000 ? `${(chartData.total/1000).toFixed(1)}K` : chartData.total.toFixed(0)}
                    </div>
                )}
            </div>
        );
    };

    /* ── Structured response renderer ── */
    const renderStructuredResponse = (data, isFollowUp) => {
        if (data.response || data.message) {
            const textContent = data.response || data.message;
            return (
                <div className="chatbot-response">
                    {isFollowUp && (
                        <div className="cb-followup-badge">↩ Follow-up</div>
                    )}
                    {formatMultiline(textContent)}
                    {data.chart_spec && renderChatChart(data.chart_spec)}
                </div>
            );
        }
        // Legacy Analyst Contract format
        return (
            <div className="chatbot-response">
                {data.data_coverage && (
                    <div className="chatbot-section-inner">
                        <div className="chatbot-title-inner">Data Coverage: {data.data_coverage}</div>
                    </div>
                )}
                {data.observations?.length > 0 && (
                    <div className="chatbot-section-inner">
                        <div className="chatbot-title-inner">Observations</div>
                        {data.observations.map((obs, i) => (
                            <div key={i} className="chatbot-bullet">{formatMessage(obs)}</div>
                        ))}
                    </div>
                )}
                {data.conclusions?.length > 0 && (
                    <div className="chatbot-section-inner">
                        <div className="chatbot-title-inner">Conclusions</div>
                        {data.conclusions.map((con, i) => (
                            <div key={i} className="chatbot-bullet">{formatMessage(con)}</div>
                        ))}
                    </div>
                )}
                {data.risks_opportunities?.length > 0 && (
                    <div className="chatbot-section-inner">
                        <div className="chatbot-title-inner">Risks & Opportunities</div>
                        {data.risks_opportunities.map((risk, i) => (
                            <div key={i} className={risk.toLowerCase().includes('risk') ? 'chatbot-risk' : 'chatbot-warning'}>
                                {formatMessage(risk)}
                            </div>
                        ))}
                    </div>
                )}
                {data.cannot_conclude?.length > 0 && (
                    <div className="chatbot-section-inner">
                        <div className="chatbot-title-inner">Data Limitations</div>
                        {data.cannot_conclude.map((item, i) => (
                            <div key={i} className="chatbot-bullet" style={{ fontStyle: 'italic', opacity: 0.75 }}>
                                {formatMessage(item)}
                            </div>
                        ))}
                    </div>
                )}
            </div>
        );
    };

    const turnCount = messages.filter(m => m.role === 'user').length;
    const showMemory = memoryContext && !memoryDismissed && turnCount > 0;

    return (
        <>
            {/* Floating Action Button */}
            <button
                className={`chatbot-fab ${isExpanded ? 'chatbot-fab--hidden' : ''}`}
                onClick={() => setIsExpanded(true)}
                aria-label="Open AI Assistant"
            >
                <span className="chatbot-fab-icon">🤖</span>
            </button>

            {/* Chat Widget Window */}
            <div className={`chatbot-widget ${isExpanded ? 'chatbot-widget--open' : ''}`}>
                <div className="chatbot-header" onClick={() => setIsExpanded(false)}>
                    <div className="chatbot-title">
                        <span>🤖</span>
                        <span>Financial AI Assistant</span>
                    </div>
                    {turnCount > 0 && (
                        <div className="cb-turn-badge">{turnCount} turn{turnCount !== 1 ? 's' : ''}</div>
                    )}
                    <button 
                        className="chatbot-close" 
                        onClick={(e) => { e.stopPropagation(); setIsExpanded(false); }} 
                        aria-label="Close chat"
                    >✖</button>
                </div>

                <div className="chatbot-body">
                    <div className="chatbot-messages">
                        {messages.length === 0 && (
                            <div className="chat-message assistant">
                                <div>
                                    <div style={{ marginBottom: '0.5rem', fontWeight: 600, color: 'var(--brand-700)' }}>
                                        👋 Hello! I'm your Financial Analyst.
                                    </div>
                                    {!analysisData ? (
                                        <div style={{ color: 'var(--amber)', marginBottom: '0.8rem', fontSize: '0.85rem' }}>
                                            ⚠️ <strong>Note:</strong> No data analyzed yet. Upload files to get detailed insights.
                                        </div>
                                    ) : (
                                        <div style={{ color: 'var(--text-secondary)', marginBottom: '0.5rem' }}>
                                            Ask me about revenue, profit, costs, margins, or trends. I use real data — no speculation.
                                        </div>
                                    )}
                                    <div className="cb-memory-hint">
                                        💡 {analysisData ? "I remember our conversation — try follow-ups like 'what about profit?'" : "Once you upload data, I can perform deep analysis and generate charts for you."}
                                    </div>
                                </div>
                            </div>
                        )}

                        {messages.map((msg, index) => (
                            <div key={index} className={`chat-message ${msg.role}`}>
                                {msg.isStructured ? (
                                    renderStructuredResponse(msg.content, msg.isFollowUp)
                                ) : (
                                    <div style={{ whiteSpace: 'pre-wrap' }}>{formatMessage(msg.content)}</div>
                                )}
                            </div>
                        ))}

                        {loading && (
                            <div className="chat-message assistant">
                                <div className="typing">
                                    <span /><span /><span />
                                </div>
                            </div>
                        )}

                        <div ref={messagesEndRef} />
                    </div>

                    {/* Chart Quick-Action pills */}
                    {isExpanded && showQaPills && messages.length === 0 && analysisData && (
                        <div className="chat-qa-bar">
                            <span className="chat-qa-label">📊 Charts:</span>
                            {CHART_PROMPTS.map((p, i) => (
                                <button key={i} className="chat-qa-pill"
                                    onClick={() => { handleSend(p.q); setShowQaPills(false); }}>
                                    {p.icon} {p.label}
                                </button>
                            ))}
                        </div>
                    )}

                    {suggestedQuestions.length > 0 && !loading && (
                        <div className="suggested-questions">
                            {suggestedQuestions.map((q, i) => (
                                <button key={i} onClick={() => handleSend(q)} className="suggested-question-pill">
                                    {q}
                                </button>
                            ))}
                        </div>
                    )}

                    {/* Memory context pill */}
                    {showMemory && (
                        <MemoryPill
                            label={memoryContext.label}
                            value={memoryContext.value}
                            onClear={() => setMemoryDismissed(true)}
                        />
                    )}

                    <div className="chatbot-input-area">
                        <input
                            type="text"
                            className="chatbot-input"
                            placeholder={turnCount > 0 ? "Ask a follow-up or new question..." : "Ask about revenue, profit, trends..."}
                            value={input}
                            onChange={(e) => setInput(e.target.value)}
                            onKeyPress={handleKeyPress}
                            disabled={loading}
                        />
                        <button
                            className="chatbot-send-btn"
                            onClick={() => handleSend()}
                            disabled={loading || !input.trim()}
                        >
                            Send
                        </button>
                    </div>
                </div>
            </div>
        </>
    );
}

export default Chatbot;
