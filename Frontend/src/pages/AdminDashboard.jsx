import { useState, useEffect } from 'react';
import client from '../api/client';
import { LogOut, Shield, Building2, Briefcase, FileText, CheckCircle, XCircle } from 'lucide-react';

export default function AdminDashboard({ user, onLogout }) {
  const [tab, setTab] = useState('companies');
  const [companies, setCompanies] = useState([]);
  const [jobs, setJobs] = useState([]);
  const [logs, setLogs] = useState([]);
  const [msg, setMsg] = useState('');
  const [logPage, setLogPage] = useState(1);
  const [hasMoreLogs, setHasMoreLogs] = useState(true);

  useEffect(() => {
    if (tab === 'companies') loadCompanies();
    if (tab === 'jobs') loadJobs();
    if (tab === 'logs') loadLogs(1);
  }, [tab]);

  const loadCompanies = async () => {
    try {
      const res = await client.get('/admin/companies');
      setCompanies(res.data.data || []);
    } catch (err) {
      setMsg('Failed to load companies');
    }
  };

  const loadJobs = async () => {
    try {
      const res = await client.get('/admin/jobs');
      setJobs(res.data.data || []);
    } catch (err) {
      setMsg('Failed to load jobs');
    }
  };

  const loadLogs = async (page = 1) => {
    try {
      const res = await client.get(`/audit?page=${page}&limit=20`);
      const newLogs = res.data.data || [];
      if (page === 1) {
        setLogs(newLogs);
      } else {
        setLogs((prev) => [...prev, ...newLogs]);
      }
      setLogPage(page);
      setHasMoreLogs(newLogs.length === 20);
    } catch (err) {
      setMsg('Failed to load audit logs');
    }
  };

  const toggleApproval = async (companyId, currentApproval) => {
    setMsg('');
    try {
      await client.patch(`/admin/companies/${companyId}/approve`, { approved: !currentApproval });
      setMsg(`Company approval status updated!`);
      loadCompanies();
    } catch (err) {
      setMsg(err.response?.data?.error?.message || 'Approval action failed');
    }
  };

  return (
    <div className="dashboard-grid">
      {/* Sidebar */}
      <div className="sidebar">
        <div className="glass-panel" style={{ textAlign: 'center' }}>
          <div style={{ width: 64, height: 64, borderRadius: '50%', background: 'linear-gradient(135deg, #ef4444, #f59e0b)', display: 'flex', alignItems: 'center', justifyContent: 'center', margin: '0 auto 12px', fontSize: 24, fontWeight: 800 }}>
            <Shield size={32} color="#fff" />
          </div>
          <h3 style={{ fontSize: '1.1rem' }}>Admin Control Center</h3>
          <p style={{ color: 'var(--text-muted)', fontSize: '0.85rem' }}>System Integrity</p>
        </div>
        <div className="glass-panel" style={{ padding: 8 }}>
          <div className={`nav-link ${tab === 'companies' ? 'active' : ''}`} onClick={() => setTab('companies')}>
            <Building2 size={18} /> Manage Companies
          </div>
          <div className={`nav-link ${tab === 'jobs' ? 'active' : ''}`} onClick={() => setTab('jobs')}>
            <Briefcase size={18} /> View Job Listings
          </div>
          <div className={`nav-link ${tab === 'logs' ? 'active' : ''}`} onClick={() => setTab('logs')}>
            <FileText size={18} /> System Audit Logs
          </div>
          <div className="nav-link" onClick={onLogout} style={{ marginTop: 8, color: 'var(--accent-red)' }}>
            <LogOut size={18} /> Logout
          </div>
        </div>
      </div>

      {/* Main Content */}
      <div>
        {msg && (
          <div style={{ background: 'rgba(99,102,241,0.12)', border: '1px solid rgba(99,102,241,0.3)', borderRadius: 10, padding: '10px 16px', marginBottom: 16, color: '#a5b4fc', fontSize: '0.9rem' }}>
            {msg}
            <span onClick={() => setMsg('')} style={{ float: 'right', cursor: 'pointer', opacity: 0.6 }}>✕</span>
          </div>
        )}

        {/* Companies Tab */}
        {tab === 'companies' && (
          <div>
            <h2 style={{ marginBottom: 16 }}>Manage Corporate Entities</h2>
            {companies.length === 0 && <p style={{ color: 'var(--text-muted)' }}>No companies registered.</p>}
            {companies.map(c => (
              <div key={c._id} className="glass-panel" style={{ marginBottom: 14 }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <div>
                    <h3 style={{ fontSize: '1.1rem' }}>{c.companyName}</h3>
                    <p style={{ color: 'var(--text-muted)', fontSize: '0.85rem', marginTop: 4 }}>Corporate Email: {c.corporateEmail}</p>
                    {c.website && <a href={c.website} target="_blank" rel="noreferrer" style={{ fontSize: '0.85rem', color: 'var(--accent-cyan)', textDecoration: 'none', display: 'block', marginTop: 4 }}>{c.website}</a>}
                    <div style={{ display: 'flex', alignItems: 'center', gap: 6, marginTop: 8 }}>
                      <span className={`badge ${c.approved ? 'badge-accepted' : 'badge-rejected'}`}>
                        {c.approved ? 'Approved' : 'Pending Approval'}
                      </span>
                    </div>
                  </div>
                  <button className={`btn ${c.approved ? 'btn-danger' : 'btn-accent'}`} onClick={() => toggleApproval(c._id, c.approved)}>
                    {c.approved ? <XCircle size={16} /> : <CheckCircle size={16} />}
                    <span style={{ marginLeft: 6 }}>{c.approved ? 'Revoke Approval' : 'Approve Company'}</span>
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}

        {/* Jobs Tab */}
        {tab === 'jobs' && (
          <div>
            <h2 style={{ marginBottom: 16 }}>System-wide Job Listings</h2>
            {jobs.length === 0 && <p style={{ color: 'var(--text-muted)' }}>No job listings on platform.</p>}
            {jobs.map(job => (
              <div key={job._id} className="glass-panel" style={{ marginBottom: 14 }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <div>
                    <h3 style={{ fontSize: '1.05rem' }}>{job.title}</h3>
                    <p style={{ color: 'var(--text-muted)', fontSize: '0.85rem', marginTop: 4 }}>Posted by: {job.companyId?.companyName || 'Unknown Company'}</p>
                    <div style={{ display: 'flex', gap: 12, marginTop: 6, alignItems: 'center' }}>
                      <span className={`badge ${job.status === 'active' ? 'badge-accepted' : job.status === 'closed' ? 'badge-rejected' : 'badge-submitted'}`}>
                        {job.status}
                      </span>
                      <span style={{ fontSize: '0.85rem', color: 'var(--text-muted)' }}>{job.applicantCount}/{job.maxApplicants} applicants</span>
                    </div>
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}

        {/* System Audit Logs Tab */}
        {tab === 'logs' && (
          <div>
            <h2 style={{ marginBottom: 16 }}>System Audit Logs</h2>
            {logs.length === 0 && <p style={{ color: 'var(--text-muted)' }}>No audit logs recorded.</p>}
            <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
              {logs.map(log => (
                <div key={log._id} className="item-card" style={{ flexDirection: 'column', alignItems: 'flex-start', gap: 8 }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', width: '100%', alignItems: 'center', flexWrap: 'wrap', gap: 8 }}>
                    <div>
                      <span className="badge badge-accepted" style={{ textTransform: 'uppercase', marginRight: 8 }}>{log.action}</span>
                      <span style={{ fontSize: '0.9rem', color: 'var(--text-muted)' }}>Actor: <strong>{log.actor}</strong> on <strong>{log.target}</strong></span>
                    </div>
                    <span style={{ fontSize: '0.75rem', color: 'var(--text-dark)' }}>{new Date(log.timestamp).toLocaleString()}</span>
                  </div>
                  {(log.before || log.after) && (
                    <details style={{ width: '100%', marginTop: 4, background: 'rgba(0,0,0,0.15)', borderRadius: 8, padding: 8 }}>
                      <summary style={{ cursor: 'pointer', fontSize: '0.8rem', color: 'var(--text-muted)' }}>View Diff Details</summary>
                      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12, marginTop: 8, fontSize: '0.75rem', fontFamily: 'monospace', overflowX: 'auto' }}>
                        <div>
                          <div style={{ color: 'var(--accent-red)', marginBottom: 4 }}>Before:</div>
                          <pre style={{ margin: 0, padding: 4, background: 'rgba(0,0,0,0.2)', borderRadius: 4 }}>{JSON.stringify(log.before, null, 2)}</pre>
                        </div>
                        <div>
                          <div style={{ color: 'var(--accent-cyan)', marginBottom: 4 }}>After:</div>
                          <pre style={{ margin: 0, padding: 4, background: 'rgba(0,0,0,0.2)', borderRadius: 4 }}>{JSON.stringify(log.after, null, 2)}</pre>
                        </div>
                      </div>
                    </details>
                  )}
                </div>
              ))}
            </div>
            {hasMoreLogs && (
              <button className="btn btn-secondary" onClick={() => loadLogs(logPage + 1)} style={{ width: '100%', marginTop: 16 }}>
                Load More Logs
              </button>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
