import { useState } from 'react'
import Sidebar from './components/Sidebar/Sidebar'
import MainHeader from './components/MainHeader/MainHeader'
import Workspace from './components/Workspace/Workspace'
import './App.css'

export type AppSection = 'text' | 'image' | 'video' | 'tts'

function App() {
  const [activeSection, setActiveSection] = useState<AppSection>('text')

  return (
    <div className="app">
      <Sidebar 
        activeSection={activeSection} 
        onSectionChange={setActiveSection} 
      />
      
      <main className="main">
        <MainHeader section={activeSection} />
        <Workspace section={activeSection} />
      </main>
    </div>
  )
}

export default App