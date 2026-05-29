import { useState } from 'react'
import { postApi } from '../utils/api'

const EXAMPLE_QUESTIONS = [
  '삼성생명 CSM이 최근 감소한 주요 원인은?',
  'K-ICS 비율이 가장 안정적인 보험사는?',
  '2025년 보험손익 전망이 가장 보수적인 리포트는?',
  '생명보험사와 손해보험사의 ROE 비교',
  'CSM 상각률이 가장 높은 보험사는?',
];

export default function Chat() {
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);

  const sendMessage = async (text) => {
    if (!text.trim()) return;

    const userMsg = { role: 'user', content: text };
    setMessages(prev => [...prev, userMsg]);
    setInput('');
    setLoading(true);

    try {
      const response = await postApi('/chat', { question: text });
      setMessages(prev => [...prev, {
        role: 'ai',
        content: response.answer,
        sources: response.sources,
      }]);
    } catch (error) {
      setMessages(prev => [...prev, {
        role: 'ai',
        content: '죄송합니다. 오류가 발생했습니다. 다시 시도해주세요.',
        sources: [],
      }]);
    }

    setLoading(false);
  };

  return (
    <div className="h-[calc(100vh-4rem)] flex flex-col animate-fade-in-up">
      <div className="mb-6">
        <h1 className="text-2xl font-bold text-white">AI 질의응답</h1>
        <p className="text-sm text-dark-400 mt-1">계리 데이터 기반 자연어 분석</p>
      </div>

      {/* 메시지 영역 */}
      <div className="flex-1 overflow-auto space-y-4 mb-6 pr-2">
        {messages.length === 0 && (
          <div className="flex flex-col items-center justify-center h-full space-y-8">
            <div className="text-center">
              <div className="w-16 h-16 mx-auto rounded-2xl bg-gradient-to-br from-primary-500 to-primary-700 flex items-center justify-center text-3xl shadow-lg shadow-primary-500/20 mb-4">
                💬
              </div>
              <h2 className="text-xl font-bold text-white mb-2">계리 전문 AI</h2>
              <p className="text-sm text-dark-400 max-w-md">
                보험사 실적 데이터와 편향 보정 전망치를 기반으로 답변합니다.
                <br />아래 예시 질문을 클릭하거나 직접 입력하세요.
              </p>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3 max-w-2xl">
              {EXAMPLE_QUESTIONS.map((q, i) => (
                <button
                  key={i}
                  onClick={() => sendMessage(q)}
                  className="text-left p-4 rounded-xl bg-dark-800/40 border border-dark-700/30 text-sm text-dark-300 hover:bg-dark-800/60 hover:border-primary-700/30 hover:text-dark-200 transition-all"
                >
                  <span className="text-primary-400 mr-2">→</span>
                  {q}
                </button>
              ))}
            </div>
          </div>
        )}

        {messages.map((msg, i) => (
          <div key={i} className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}>
            <div className={`chat-bubble ${msg.role}`}>
              <p className="whitespace-pre-wrap text-sm">{msg.content}</p>
              {msg.sources && msg.sources.length > 0 && (
                <div className="mt-3 pt-2 border-t border-white/10">
                  <p className="text-xs opacity-60">📎 출처: {msg.sources.join(', ')}</p>
                </div>
              )}
            </div>
          </div>
        ))}

        {loading && (
          <div className="flex justify-start">
            <div className="chat-bubble ai">
              <div className="flex items-center gap-2">
                <div className="flex gap-1">
                  <div className="w-2 h-2 rounded-full bg-primary-400 animate-bounce" style={{ animationDelay: '0ms' }} />
                  <div className="w-2 h-2 rounded-full bg-primary-400 animate-bounce" style={{ animationDelay: '150ms' }} />
                  <div className="w-2 h-2 rounded-full bg-primary-400 animate-bounce" style={{ animationDelay: '300ms' }} />
                </div>
                <span className="text-xs text-dark-400">분석 중...</span>
              </div>
            </div>
          </div>
        )}
      </div>

      {/* 입력 영역 */}
      <div className="glass-card p-4">
        <form
          onSubmit={(e) => { e.preventDefault(); sendMessage(input); }}
          className="flex items-center gap-3"
        >
          <input
            id="chat-input"
            type="text"
            value={input}
            onChange={e => setInput(e.target.value)}
            placeholder="보험 계리 관련 질문을 입력하세요..."
            className="flex-1 bg-dark-800/60 border border-dark-700/30 text-white rounded-xl px-4 py-3 text-sm focus:outline-none focus:ring-2 focus:ring-primary-500/50 placeholder-dark-500"
            disabled={loading}
          />
          <button
            type="submit"
            disabled={loading || !input.trim()}
            className="bg-gradient-to-r from-primary-500 to-primary-600 text-white px-6 py-3 rounded-xl text-sm font-medium hover:from-primary-400 hover:to-primary-500 transition-all disabled:opacity-50 disabled:cursor-not-allowed shadow-lg shadow-primary-500/20"
          >
            전송
          </button>
        </form>
        <p className="text-xs text-dark-500 mt-2 text-center">
          ⚠ 본 시스템의 전망치는 투자 목적이 아닌 내부 계리 분석용입니다.
        </p>
      </div>
    </div>
  );
}
