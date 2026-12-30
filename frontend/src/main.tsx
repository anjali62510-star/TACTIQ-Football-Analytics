import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import App from './App'
import './styles/tokens.css'
import './styles/app.css'
import './styles/product.css'
import './styles/light-system.css'
import './styles/editorial.css'
import './styles/experience.css'

const root = document.getElementById('root')
if (!root) throw new Error('Application root is missing')
createRoot(root).render(<StrictMode><App /></StrictMode>)

import './features/players/players.css'
import './features/teams/teams.css'
import './features/comparison/comparison.css'
