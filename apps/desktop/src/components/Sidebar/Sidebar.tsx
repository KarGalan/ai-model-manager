import type { AppSection } from '../../App'
import './Sidebar.css'

interface SidebarProps {
  activeSection: AppSection
  onSectionChange: (section: AppSection) => void
}

function Sidebar({ activeSection, onSectionChange }: SidebarProps) {
  return (
    <aside className="sidebar">
      <div className="logo">
        <div className="logo-icon">N</div>
        <span>NexusAI</span>
      </div>

      <button className="new-btn">
        {activeSection === 'text' ? '+ New chat' : '+ New creation'}
      </button>

      <nav className="nav">
        <button 
          className={`nav-item ${activeSection === 'text' ? 'active' : ''}`}
          onClick={() => onSectionChange('text')}
        >
          Generate text
        </button>

        <button 
          className={`nav-item ${activeSection === 'image' ? 'active' : ''}`}
          onClick={() => onSectionChange('image')}
        >
          Generate image
        </button>

        <button 
          className={`nav-item ${activeSection === 'video' ? 'active' : ''}`}
          onClick={() => onSectionChange('video')}
        >
          Generate video
        </button>

        <button 
          className={`nav-item ${activeSection === 'tts' ? 'active' : ''}`}
          onClick={() => onSectionChange('tts')}
        >
          Text to speech
        </button>
      </nav>

      <div className="sidebar-bottom">
        <button className="nav-item">My installs</button>
        <button className="nav-item">Settings</button>
      </div>
    </aside>
  )
}

export default Sidebar