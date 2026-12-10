import { useState } from 'react'
import Sidebar from './components/Sidebar/Sidebar'
import MainHeader from './components/MainHeader/MainHeader'
import Workspace from './components/Workspace/Workspace'
import './App.css'

export type AppSection = 'text' | 'image' | 'video' | 'tts'

function App() {
  const [activeSection, setActiveSection] = useState<AppSection>('text')
  const [newChatSignal, setNewChatSignal] = useState(0)

  return (
    <div className="app">
      <Sidebar
        activeSection={activeSection}
        onSectionChange={setActiveSection}
        onNewChat={() => setNewChatSignal(previous => previous + 1)}
      />

      <main className="main">
        <MainHeader section={activeSection} />
        <Workspace section={activeSection} newChatSignal={newChatSignal} />
      </main>
    </div>
  )
}

export default App