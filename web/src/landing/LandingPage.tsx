import { Closing } from './sections/Closing'
import { Cost } from './sections/Cost'
import { FloatingNav } from './sections/FloatingNav'
import { Hero } from './sections/Hero'
import { HowItWorks } from './sections/HowItWorks'
import { Privacy } from './sections/Privacy'
import { Rules } from './sections/Rules'

export function LandingPage() {
  return (
    <div id="top" className="bg-ground text-ink">
      <FloatingNav />
      <Hero />
      <main>
        <HowItWorks />
        <Rules />
        <Privacy />
        <Cost />
      </main>
      <Closing />
    </div>
  )
}
