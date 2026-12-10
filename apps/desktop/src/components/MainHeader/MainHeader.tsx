import type { AppSection } from '../../App'
import './MainHeader.css'

interface MainHeaderProps {
  section: AppSection
}

const titles: Record<AppSection, { title: string; subtitle: string }> = {
  text: {
    title: 'Chat Studio',
    subtitle: 'Think, write and explore with your AI assistant'
  },
  image: {
    title: 'Image Studio',
    subtitle: 'Create with the right model for your idea'
  },
  video: {
    title: 'Video Studio',
    subtitle: 'Generate videos from your ideas'
  },
  tts: {
    title: 'Speech Studio',
    subtitle: 'Turn text into natural speech'
  }
}

function MainHeader({ section }: MainHeaderProps) {
  const { title, subtitle } = titles[section]

  return (
    <header className="main-header">
      <div>
        <h1>{title}</h1>
        <p>{subtitle}</p>
      </div>
      <div className="credits">+ 248 credits</div>
    </header>
  )
}

export default MainHeader