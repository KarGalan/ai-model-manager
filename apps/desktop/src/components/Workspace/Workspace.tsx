import type { AppSection } from '../../App'
import ChatStudio from '../ChatStudio/chatStudio'
import './Workspace.css'

interface WorkspaceProps {
  section: AppSection
}

function Workspace({ section }: WorkspaceProps) {
  return (
    <div className="workspace">
      {section === 'text' && <ChatStudio />}
      
      {section !== 'text' && (
        <div className="placeholder">
          Раздел «{section}» пока в разработке
        </div>
      )}
    </div>
  )
}

export default Workspace