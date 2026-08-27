import { useState, useEffect } from 'react';
import client from '../api/client';
import { LogOut, Plus, Users, Briefcase, ChevronDown, Trash2 } from 'lucide-react';

export default function CompanyDashboard({ user, onLogout }) {
  const [tab, setTab] = useState('jobs');
  const [jobs, setJobs] = useState([]);
  const [selectedJob, setSelectedJob] = useState(null);
  const [applicants, setApplicants] = useState([]);
  const [showCreate, setShowCreate] = useState(false);
  const [msg, setMsg] = useState('');
  const [bulkDays, setBulkDays] = useState(7);

  const [form, setForm] = useState({ title: '', description: '', stipend: '', location: 'remote', applicationDeadline: '', maxApplicants: '', requiredSkills: '', preferredSkills: '' });

  useEffect(() => { loadJobs(); }, []);

  const loadJobs = async () => { try { const r = await client.get('/jobs/company'); setJobs(r.data.data || []); } catch {} };

  const loadApplicants = async (jobId) => {
    setSelectedJob(jobId);
    try { const r = await client.get(`/applications/job/${jobId}`); setApplicants(r.data.data || []); } catch { setApplicants([]); }
  };

  const createJob = async (e) => {
    e.preventDefault(); setMsg('');
    try {
      const reqSkills = form.requiredSkills.split(',').map(s => s.trim()).filter(Boolean);
      const prefSkills = form.preferredSkills.split(',').map(s => s.trim()).filter(Boolean);
      await client.post('/jobs', {
        title: form.title, description: form.description,
        stipend: form.stipend ? parseInt(form.stipend) : undefined,
        location: form.location,
        applicationDeadline: form.applicationDeadline,
        maxApplicants: parseInt(form.maxApplicants),
        requiredSkills: reqSkills, preferredSkills: prefSkills
      });
      setMsg('Job created in draft! Use status button to activate.');
      setShowCreate(false);
      setForm({ title: '', description: '', stipend: '', location: 'remote', applicationDeadline: '', maxApplicants: '', requiredSkills: '', preferredSkills: '' });
      loadJobs();
    } catch (err) { setMsg(err.response?.data?.error?.message || 'Failed to create job'); }
  };

  const updateJobStatus = async (jobId, status) => {
    try {
      await client.patch(`/jobs/${jobId}/status`, { status });
      setMsg(`Job status updated to ${status}`);
      loadJobs();
    } catch (err) { setMsg(err.response?.data?.error?.message || 'Status update failed'); }
  };

  const updateAppStatus = async (appId, status) => {
    try {
      await client.patch(`/applications/${appId}/status`, { status });
      setMsg(`Applicant status updated to ${status}`);
      if (selectedJob) loadApplicants(selectedJob);
    } catch (err) { setMsg(err.response?.data?.error?.message || 'Update failed'); }
  };

  const bulkReject = async () => {
    try {
      const r = await client.patch('/applications/bulk-update', { daysOld: bulkDays, status: 'rejected' });
      setMsg(`Bulk rejected ${r.data.data.modifiedCount} stale applications.`);
    } catch (err) { setMsg(err.response?.data?.error?.message || 'Bulk update failed'); }
  };

  const statusColor = (s) => ({ draft: '#9ca3af', active: '#10b981', closed: '#ef4444' }[s] || '#6b7280');
  const scoreColor = (score) => score >= 70 ? '#10b981' : score >= 40 ? '#f59e0b' : '#ef4444';

  const nextStatus = { submitted: ['under_review', 'rejected'], under_review: ['shortlisted', 'rejected'], shortlisted: ['offer_extended', 'rejected'] };

  return (
    <div className="dashboard-grid">
      {/* Sidebar */}
      <div className="sidebar">
        <div className="glass-panel" style={{ textAlign: 'center' }}>
          <div style={{ width: 64, height: 64, borderRadius: '50%', background: 'linear-gradient(135deg, #06b6d4, #6366f1)', display: 'flex', alignItems: 'center', justifyContent: 'center', margin: '0 auto 12px', fontSize: 28, fontWeight: 800 }}>C</div>
          <h3 style={{ fontSize: '1.1rem' }}>Company Dashboard</h3>
          <p style={{ color: 'var(--text-muted)', fontSize: '0.85rem' }}>Manage Listings</p>
        </div>
        <div className="glass-panel" style={{ padding: 8 }}>
          <div className={`nav-link ${tab === 'jobs' ? 'active' : ''}`} onClick={() => { setTab('jobs'); setSelectedJob(null); }}>
            <Briefcase size={18} /> My Listings
          </div>
          <div className={`nav-link ${tab === 'applicants' ? 'active' : ''}`} onClick={() => setTab('applicants')}>
            <Users size={18} /> Applicants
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

        {/* Create Job Modal */}
        {showCreate && (
          <div className="glass-panel" style={{ marginBottom: 20 }}>
            <h3 style={{ marginBottom: 14 }}>Create New Job Listing</h3>
            <form onSubmit={createJob} style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
              <input placeholder="Job Title *" value={form.title} onChange={e => setForm({ ...form, title: e.target.value })} required />
              <textarea placeholder="Job Description *" value={form.description} onChange={e => setForm({ ...form, description: e.target.value })} required rows={3} />
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
                <input 
                  placeholder="Stipend (₹)" 
                  type="text" 
                  inputMode="numeric"
                  value={form.stipend} 
                  onChange={e => {
                    if (e.target.value === '' || /^\d+$/.test(e.target.value)) {
                      setForm({ ...form, stipend: e.target.value });
                    }
                  }} 
                />
                <select value={form.location} onChange={e => setForm({ ...form, location: e.target.value })}>
                  <option value="remote">Remote</option>
                  <option value="hybrid">Hybrid</option>
                  <option value="onsite">Onsite</option>
                </select>
                <input 
                  placeholder="Max Applicants *" 
                  type="text" 
                  inputMode="numeric"
                  value={form.maxApplicants} 
                  onChange={e => {
                    if (e.target.value === '' || /^\d+$/.test(e.target.value)) {
                      setForm({ ...form, maxApplicants: e.target.value });
                    }
                  }} 
                  required 
                />
                <input type="date" value={form.applicationDeadline} onChange={e => setForm({ ...form, applicationDeadline: e.target.value })} required />
              </div>
              <input placeholder="Required Skills (comma separated, e.g. React, Node.js)" value={form.requiredSkills} onChange={e => setForm({ ...form, requiredSkills: e.target.value })} />
              <input placeholder="Preferred Skills (comma separated)" value={form.preferredSkills} onChange={e => setForm({ ...form, preferredSkills: e.target.value })} />
              <div style={{ display: 'flex', gap: 8 }}>
                <button className="btn btn-primary" type="submit">Create (Draft)</button>
                <button className="btn btn-secondary" type="button" onClick={() => setShowCreate(false)}>Cancel</button>
              </div>
            </form>
          </div>
        )}

        {/* Jobs Tab */}
        {(tab === 'jobs' || !selectedJob) && !showCreate && (
          <div>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 16 }}>
              <h2>Job Listings</h2>
              <div style={{ display: 'flex', gap: 8 }}>
                <button className="btn btn-primary" onClick={() => setShowCreate(true)}><Plus size={16} /> New Listing</button>
                <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                  <input type="number" value={bulkDays} onChange={e => setBulkDays(e.target.value)} style={{ width: 60 }} placeholder="days" />
                  <button className="btn btn-danger" onClick={bulkReject} style={{ fontSize: '0.8rem', padding: '8px 12px' }}><Trash2 size={14} /> Bulk Reject</button>
                </div>
              </div>
            </div>
            {jobs.length === 0 && <p style={{ color: 'var(--text-muted)' }}>No job listings yet. Create one!</p>}
            {jobs.map(job => (
              <div key={job._id} className="glass-panel" style={{ marginBottom: 14 }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <div>
                    <h3 style={{ fontSize: '1.05rem' }}>{job.title}</h3>
                    <div style={{ display: 'flex', gap: 12, marginTop: 6, alignItems: 'center' }}>
                      <span className="badge" style={{ background: `${statusColor(job.status)}22`, color: statusColor(job.status), border: `1px solid ${statusColor(job.status)}44` }}>
                        {job.status}
                      </span>
                      <span style={{ fontSize: '0.85rem', color: 'var(--text-muted)' }}>{job.applicantCount}/{job.maxApplicants} applicants</span>
                      <span style={{ fontSize: '0.85rem', color: 'var(--text-dark)' }}>{job.location}</span>
                    </div>
                  </div>
                  <div style={{ display: 'flex', gap: 6 }}>
                    {job.status === 'draft' && <button className="btn btn-accent" onClick={() => updateJobStatus(job._id, 'active')} style={{ fontSize: '0.8rem', padding: '8px 14px' }}>Activate</button>}
                    {job.status === 'active' && <button className="btn btn-danger" onClick={() => updateJobStatus(job._id, 'closed')} style={{ fontSize: '0.8rem', padding: '8px 14px' }}>Close</button>}
                    <button className="btn btn-secondary" onClick={() => { loadApplicants(job._id); setTab('applicants'); }} style={{ fontSize: '0.8rem', padding: '8px 14px' }}>
                      <Users size={14} /> View Applicants
                    </button>
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}

        {/* Applicants Tab */}
        {tab === 'applicants' && selectedJob && (
          <div>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 16 }}>
              <h2>Applicants</h2>
              <button className="btn btn-secondary" onClick={() => { setTab('jobs'); setSelectedJob(null); }}>← Back to Jobs</button>
            </div>
            {applicants.length === 0 && <p style={{ color: 'var(--text-muted)' }}>No applicants for this listing yet.</p>}
            {applicants.map(app => (
              <div key={app._id} className="glass-panel" style={{ marginBottom: 14 }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <div>
                    <div style={{ fontWeight: 600, fontSize: '1rem' }}>{app.studentId?.name || 'Student'}</div>
                    <div style={{ fontSize: '0.85rem', color: 'var(--text-muted)', marginTop: 2 }}>
                      {app.studentId?.college} · {app.studentId?.branch} · CGPA: {app.studentId?.cgpa}
                    </div>
                    <div style={{ display: 'flex', gap: 8, marginTop: 8, alignItems: 'center' }}>
                      <span className={`badge ${app.status === 'submitted' ? 'badge-submitted' : app.status === 'under_review' ? 'badge-review' : app.status === 'shortlisted' ? 'badge-shortlisted' : app.status === 'offer_extended' ? 'badge-accepted' : 'badge-rejected'}`}>
                        {app.withdrawn ? 'Withdrawn' : app.status?.replace('_', ' ')}
                      </span>
                      <span style={{ fontSize: '0.85rem', fontWeight: 700, color: scoreColor(app.matchScore) }}>
                        Match: {app.matchScore}%
                      </span>
                    </div>
                  </div>
                  {!app.withdrawn && nextStatus[app.status] && (
                    <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                      {nextStatus[app.status].map(s => (
                        <button key={s} className={`btn ${s === 'rejected' ? 'btn-danger' : 'btn-accent'}`}
                          onClick={() => updateAppStatus(app._id, s)}
                          style={{ fontSize: '0.75rem', padding: '6px 12px' }}>
                          {s.replace('_', ' ')}
                        </button>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}