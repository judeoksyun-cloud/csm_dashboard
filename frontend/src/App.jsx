import { Routes, Route } from 'react-router-dom'
import Layout from './components/Layout'
import Overview from './pages/Overview'
import CompanyDetail from './pages/CompanyDetail'
import Comparison from './pages/Comparison'
import Forecast from './pages/Forecast'
import Chat from './pages/Chat'

export default function App() {
  return (
    <Layout>
      <Routes>
        <Route path="/" element={<Overview />} />
        <Route path="/company/:id" element={<CompanyDetail />} />
        <Route path="/comparison" element={<Comparison />} />
        <Route path="/forecast" element={<Forecast />} />
        <Route path="/chat" element={<Chat />} />
      </Routes>
    </Layout>
  )
}
