import { useState } from 'react'
import './chatStudio.css'

function ChatStudio() {
  const [message, setMessage] = useState('')

  return (
    <div className="chat-studio">
      {/* Выбор модели */}
      <div className="model-selector">
        <div className="model-badge">
          <span className="dot"></span>
          Nexus LLM
          <span className="arrow">▾</span>
        </div>
      </div>

      {/* Область сообщений */}
      <div className="messages-area">
        {/* Пример сообщений (пока статичные) */}
        <div className="message assistant">
          
        </div>
      </div>

      {/* Поле ввода */}
      <div className="input-area">
        <div className="input-wrapper">
          <button className="attach-btn">+</button>
          
          <input
            type="text"
            placeholder="Message Nexus LLM..."
            value={message}
            onChange={(e) => setMessage(e.target.value)}
          />

          <span className="hint">Enter to send</span>

          <button className="send-btn">
            Send message
          </button>
        </div>
      </div>
    </div>
  )
}

export default ChatStudio