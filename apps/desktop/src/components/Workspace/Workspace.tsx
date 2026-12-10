import type { AppSection } from '../../App'
import ChatStudio from '../ChatStudio/chatStudio'
import './workspace.css'

interface WorkspaceProps {
  section: AppSection
  newChatSignal: number
}

function Workspace({ section, newChatSignal }: WorkspaceProps) {
  return (
    <div className="workspace">
      {section === 'text' && <ChatStudio newChatSignal={newChatSignal} />}

      {section !== 'text' && (
        <div className="placeholder">
          Раздел «{section}» пока в разработке
        </div>
      )}
    </div>
  )
}

export default Workspace