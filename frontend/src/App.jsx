
import { useState } from 'react'
import {
  Activity, LayoutDashboard, Map, History, Trees,
  Bell, Search, Menu, Wifi, ShieldCheck,
  Camera, AudioLines, ArrowUpRight
} from 'lucide-react'
import './App.css'

const stats = [
  { label: 'Total Observations', value: '1,284', change: '+12.8%', icon: Activity },
  { label: 'Wildlife Detections', value: '846', change: '+8.4%', icon: Camera },
  { label: 'Audio Detections', value: '438', change: '+6.2%', icon: AudioLines },
  { label: 'Verified Reports', value: '92.6%', change: '+4.3%', icon: ShieldCheck },
]

const observations = [
  { id: 'OBS-001', species: 'Indian Elephant', type: 'Visual', confidence: 96, status: 'Verified', time: '10:42 AM' },
  { id: 'OBS-002', species: 'Malabar Whistling Thrush', type: 'Audio', confidence: 89, status: 'Verified', time: '10:28 AM' },
  { id: 'OBS-003', species: 'Bengal Tiger', type: 'Visual', confidence: 72, status: 'Needs Review', time: '09:56 AM' },
  { id: 'OBS-004', species: 'Indian Peafowl', type: 'Audio', confidence: 94, status: 'Verified', time: '09:31 AM' },
  { id: 'OBS-005', species: 'Leopard', type: 'Visual', confidence: 41, status: 'Low Confidence', time: '09:12 AM' },
]

function App() {
  const [activeTab, setActiveTab] = useState('Live Analysis')
  const [menuOpen, setMenuOpen] = useState(false)

  const navigation = [
    { label: 'Live Analysis', icon: LayoutDashboard },
    { label: 'Map View', icon: Map },
    { label: 'History & Analytics', icon: History },
  ]

  return (
    <div className="app-shell">
      <aside className={`sidebar ${menuOpen ? 'sidebar-open' : ''}`}>
        <div className="brand">
          <div className="brand-icon"><Trees size={23} /></div>
          <div>
            <h2>WILD<span>SENSE</span></h2>
            <p>FOREST INTELLIGENCE</p>
          </div>
        </div>

        <div className="nav-heading">WORKSPACE</div>
        <nav className="navigation">
          {navigation.map(({ label, icon: Icon }) => (
            <button
              key={label}
              className={`nav-item ${activeTab === label ? 'active' : ''}`}
              onClick={() => {
                setActiveTab(label)
                setMenuOpen(false)
              }}
            >
              <Icon size={19} />
              <span>{label}</span>
            </button>
          ))}
        </nav>

        <div className="sidebar-bottom">
          <div className="system-card">
            <div className="system-dot" />
            <div>
              <strong>System Ready</strong>
              <p>Frontend initialized</p>
            </div>
          </div>
          <p className="sidebar-version">WILDSENSE • HACKATHON 2026</p>
        </div>
      </aside>

      <main className="main-area">
        <header className="topbar">
          <div className="topbar-left">
            <button className="menu-button" onClick={() => setMenuOpen(!menuOpen)}>
              <Menu size={21} />
            </button>
            <div>
              <p className="breadcrumb">Workspace / <span>{activeTab}</span></p>
              <h1>{activeTab}</h1>
            </div>
          </div>
          <div className="topbar-right">
            <div className="connection-status">
              <span className="connection-dot" />
              Backend not connected
            </div>
            <button className="icon-button" aria-label="Notifications">
              <Bell size={19} />
            </button>
            <div className="avatar">WS</div>
          </div>
        </header>

        <div className="page-content">
          <section className="welcome-row">
            <div>
              <p className="eyebrow">FOREST MONITORING PLATFORM</p>
              <h2>Environmental Overview</h2>
              <p className="muted">Monitor wildlife activity and ecosystem intelligence.</p>
            </div>
            <div className="live-indicator"><span /> LIVE MONITORING</div>
          </section>

          <section className="stats-grid">
            {stats.map(({ label, value, change, icon: Icon }) => (
              <article className="stat-card" key={label}>
                <div className="stat-top">
                  <span>{label}</span>
                  <div className="stat-icon"><Icon size={19} /></div>
                </div>
                <div className="stat-bottom">
                  <strong>{value}</strong>
                  <span className="stat-change">{change} <ArrowUpRight size={14} /></span>
                </div>
                <p className="stat-note">Sample dashboard data</p>
              </article>
            ))}
          </section>

          {activeTab === 'Live Analysis' && (
            <section className="content-grid">
              <article className="panel activity-panel">
                <div className="panel-heading">
                  <div>
                    <h3>Recent Observations</h3>
                    <p>Latest wildlife activity reports</p>
                  </div>
                  <button className="text-button" onClick={() => setActiveTab('History & Analytics')}>
                    View history <ArrowUpRight size={15} />
                  </button>
                </div>
                <div className="table-wrap">
                  <table>
                    <thead>
                      <tr>
                        <th>OBSERVATION</th>
                        <th>SPECIES</th>
                        <th>TYPE</th>
                        <th>CONFIDENCE</th>
                        <th>STATUS</th>
                        <th>TIME</th>
                      </tr>
                    </thead>
                    <tbody>
                      {observations.map((item) => (
                        <tr key={item.id}>
                          <td className="id-cell">{item.id}</td>
                          <td className="species-cell">{item.species}</td>
                          <td>{item.type}</td>
                          <td>
                            <div className="confidence">
                              <span>{item.confidence}%</span>
                              <div className="progress"><span style={{ width: `${item.confidence}%` }} /></div>
                            </div>
                          </td>
                          <td><span className={`status ${item.status.toLowerCase().replaceAll(' ', '-')}`}>{item.status}</span></td>
                          <td className="time-cell">{item.time}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </article>

              <article className="panel quick-panel">
                <div className="panel-heading">
                  <div>
                    <h3>Evidence Analysis</h3>
                    <p>Multimodal detection workspace</p>
                  </div>
                </div>
                <div className="evidence-option">
                  <div className="evidence-icon"><Camera size={21} /></div>
                  <div><strong>Visual Evidence</strong><p>Image-based detection</p></div>
                  <span className="mock-tag">UI READY</span>
                </div>
                <div className="evidence-option">
                  <div className="evidence-icon audio"><AudioLines size={21} /></div>
                  <div><strong>Audio Evidence</strong><p>Sound classification</p></div>
                  <span className="mock-tag">UI READY</span>
                </div>
                <div className="info-box">
                  <Wifi size={17} />
                  <p>Analysis results will appear here when the AI service is connected.</p>
                </div>
              </article>
            </section>
          )}

          {activeTab === 'Map View' && (
            <section className="panel placeholder-panel">
              <Map size={36} />
              <h3>Wildlife Map</h3>
              <p>Map integration will be added in the next development step.</p>
              <span className="mock-tag">MAP MODULE PENDING</span>
            </section>
          )}

          {activeTab === 'History & Analytics' && (
            <section className="panel activity-panel">
              <div className="panel-heading">
                <div>
                  <h3>Observation History</h3>
                  <p>Review recorded wildlife observations</p>
                </div>
                <div className="search-box"><Search size={16} /><span>Search observations</span></div>
              </div>
              <div className="table-wrap">
                <table>
                  <thead><tr><th>ID</th><th>SPECIES</th><th>TYPE</th><th>CONFIDENCE</th><th>STATUS</th><th>TIME</th></tr></thead>
                  <tbody>
                    {observations.map((item) => (
                      <tr key={item.id}>
                        <td className="id-cell">{item.id}</td>
                        <td className="species-cell">{item.species}</td>
                        <td>{item.type}</td>
                        <td>{item.confidence}%</td>
                        <td><span className={`status ${item.status.toLowerCase().replaceAll(' ', '-')}`}>{item.status}</span></td>
                        <td>{item.time}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          )}

          <footer className="footer">
            <span>WILDSENSE © 2026</span>
            <span>Hackathon Prototype • Sample data for UI development</span>
          </footer>
        </div>
      </main>
    </div>
  )
}

export default App
