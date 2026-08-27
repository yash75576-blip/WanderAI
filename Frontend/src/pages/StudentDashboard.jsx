import { useState, useEffect } from 'react';
import client from '../api/client';
import { LogOut, User, Briefcase, Bell, Sparkles, ChevronRight, MapPin, DollarSign, Clock } from 'lucide-react';

const TABS = ['profile', 'jobs', 'applications', 'notifications'];

export default function StudentDashboard({ user, onLogout }) {
  const [tab, setTab] = useState('profile');
  const [profile, setProfile] = useState(null);
  const [jobs, setJobs] = useState([]);
  const [apps, setApps] = useState([]);
  const [notifs, setNotifs] = useState([]);
  const [skills, setSkills] = useState([]);
  const [aiTips, setAiTips] = useState([]);
  const [msg, setMsg] = useState('');
  const [editMode, setEditMode] = useState(false);
  const [form, setForm] = useState({});
  const [skillInput, setSkillInput] = useState('');
  const [targetCompany, setTargetCompany] = useState('');

  useEffect(() => { loadProfile(); }, []);
  useEffect(() => {
    if (tab === 'jobs') loadJobs();
    if (tab === 'applications') loadApps();
    if (tab === 'notifications') loadNotifs();
  }, [tab]);

  const loadProfile = async () => {
    try {
      const res = await client.get('/students/me');
      const s = res.data.data.student;
      setProfile(s);
      setSkills(s.skills || []);
      setForm({ name: s.name, college: s.college, branch: s.branch, graduationYear: s.graduationYear, cgpa: s.cgpa, bio: s.bio, resumeUrl: s.resumeUrl, githubUrl: s.githubUrl, linkedinUrl: s.linkedinUrl });
    } catch {}
  };
  const loadJobs = async () => { try { const r = await client.get('/jobs'); setJobs(r.data.data.jobs || []); } catch {} };
  const loadApps = async () => { try { const r = await client.get('/applications/student'); setApps(r.data.data || []); } catch {} };
  const loadNotifs = async () => { try { const r = await client.get('/notifications'); setNotifs(r.data.data || []); } catch {} };

  const saveProfile = async () => {
    setMsg('');
    try {
      let finalSkills = [...skills];
      const s = skillInput.trim();
      if (s && !finalSkills.find(sk => (typeof sk === 'string' ? sk : sk.name).toLowerCase() === s.toLowerCase())) {
        finalSkills.push(s);
        setSkillInput('');
      }

      const skillNames = finalSkills.map(sk => typeof sk === 'string' ? sk : sk.name);
      await client.put('/students/me', { ...form, skills: skillNames });
      await loadProfile();
      setEditMode(false);
      setMsg('Profile updated!');
    } catch (err) { setMsg(err.response?.data?.error?.message || 'Update failed'); }
  };

  const loadAiTips = async () => {
    setAiTips([]);
    try {
      const r = await client.post('/students/me/ai-profile-tips', { targetCompany });
      setAiTips(r.data.data.tips || []);
    } catch { setAiTips(['Could not load AI tips at this time.']); }
  };

  const applyJob = async (jobId) => {
    try {
      await client.post(`/jobs/${jobId}/apply`);
      setMsg('Application submitted!');
      loadJobs();
    } catch (err) { setMsg(err.response?.data?.error?.message || 'Apply failed'); }
  };

  const withdrawApp = async (appId) => {
    try {
      await client.patch(`/applications/${appId}/withdraw`);
      setMsg('Application withdrawn.');
      loadApps();
    } catch (err) { setMsg(err.response?.data?.error?.message || 'Withdraw failed'); }
  };

  const markRead = async (id) => {
    try { await client.patch(`/notifications/${id}/read`); loadNotifs(); } catch {}
  };
  const markAllRead = async () => {
    try { await client.patch('/notifications/read-all'); loadNotifs(); } catch {}
  };

  const addSkill = () => {
    const s = skillInput.trim();
    if (s && !skills.find(sk => (typeof sk === 'string' ? sk : sk.name).toLowerCase() === s.toLowerCase())) {
      setSkills([...skills, s]);
      setSkillInput('');
    }
  };

  const removeSkill = (idx) => setSkills(skills.filter((_, i) => i !== idx));

  const scoreColor = (score) => score >= 70 ? '#10b981' : score >= 40 ? '#f59e0b' : '#ef4444';
  const statusBadge = (status) => {
    const map = { submitted: 'badge-submitted', under_review: 'badge-review', shortlisted: 'badge-shortlisted', offer_extended: 'badge-accepted', rejected: 'badge-rejected' };
    return map[status] || 'badge-submitted';
  };

  return (
    <div className="dashboard-grid">
      {/* Sidebar */}
      <div className="sidebar">
        <div className="glass-panel" style={{ textAlign: 'center' }}>
          <div style={{ width: 64, height: 64, borderRadius: '50%', background: 'linear-gradient(135deg, #6366f1, #06b6d4)', display: 'flex', alignItems: 'center', justifyContent: 'center', margin: '0 auto 12px', fontSize: 28, fontWeight: 800 }}>
            {profile?.name?.[0]?.toUpperCase() || 'S'}
          </div>
          <h3 style={{ fontSize: '1.1rem' }}>{profile?.name || 'Student'}</h3>
          <p style={{ color: 'var(--text-muted)', fontSize: '0.85rem' }}>{profile?.college || ''}</p>
          {profile?.profileScore !== undefined && (
            <div style={{ marginTop: 12 }}>
              <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)', marginBottom: 4 }}>PROFILE SCORE</div>
              <div style={{ position: 'relative', width: 80, height: 80, margin: '0 auto', borderRadius: '50%', background: `conic-gradient(${scoreColor(profile.profileScore)} ${profile.profileScore * 3.6}deg, rgba(255,255,255,0.05) 0deg)`, display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
                <div style={{ width: 60, height: 60, borderRadius: '50%', background: 'var(--bg-secondary)', display: 'flex', alignItems: 'center', justifyContent: 'center', fontWeight: 800, fontSize: '1.2rem', color: scoreColor(profile.profileScore) }}>
                  {profile.profileScore}
                </div>
              </div>
            </div>
          )}
        </div>
        <div className="glass-panel" style={{ padding: 8 }}>
          {[
            { key: 'profile', icon: <User size={18} />, label: 'My Profile' },
            { key: 'jobs', icon: <Briefcase size={18} />, label: 'Browse Jobs' },
            { key: 'applications', icon: <ChevronRight size={18} />, label: 'Applications' },
            { key: 'notifications', icon: <Bell size={18} />, label: 'Notifications' },
          ].map(t => (
            <div key={t.key} className={`nav-link ${tab === t.key ? 'active' : ''}`} onClick={() => setTab(t.key)}>
              {t.icon} {t.label}
            </div>
          ))}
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

        {/* Profile Tab */}
        {tab === 'profile' && profile && (
          <div className="glass-panel">
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 20, flexWrap: 'wrap', gap: 12 }}>
              <h2>My Profile</h2>
              <div style={{ display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap' }}>
                <input placeholder="Target Company (e.g. Google)" value={targetCompany} onChange={e => setTargetCompany(e.target.value)} style={{ padding: '8px 12px', fontSize: '0.85rem', maxWidth: 220, borderRadius: 8, border: '1px solid rgba(255,255,255,0.1)', background: 'rgba(0,0,0,0.2)', color: 'white' }} />
                <button className="btn btn-accent" onClick={loadAiTips}><Sparkles size={16} /> AI Tips</button>
                <button className="btn btn-secondary" onClick={() => setEditMode(!editMode)}>{editMode ? 'Cancel' : 'Edit'}</button>
              </div>
            </div>
            {aiTips.length > 0 && (
              <div style={{ background: 'rgba(6,182,212,0.08)', border: '1px solid rgba(6,182,212,0.2)', borderRadius: 12, padding: 16, marginBottom: 20 }}>
                <div style={{ fontWeight: 700, color: 'var(--accent-cyan)', marginBottom: 8, display: 'flex', alignItems: 'center', gap: 6 }}><Sparkles size={16} /> AI Profile Tips</div>
                {aiTips.map((tip, i) => <p key={i} style={{ color: 'var(--text-muted)', fontSize: '0.9rem', marginBottom: 4 }}>{tip}</p>)}
              </div>
            )}
            {editMode ? (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
                <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
                  <input placeholder="Name" value={form.name || ''} onChange={e => setForm({ ...form, name: e.target.value })} />
                  <input placeholder="College" value={form.college || ''} onChange={e => setForm({ ...form, college: e.target.value })} />
                  <input placeholder="Branch" value={form.branch || ''} onChange={e => setForm({ ...form, branch: e.target.value })} />
                  <input placeholder="Graduation Year" type="number" value={form.graduationYear || ''} onChange={e => setForm({ ...form, graduationYear: e.target.value })} />
                  <input placeholder="CGPA" type="number" step="0.01" value={form.cgpa || ''} onChange={e => setForm({ ...form, cgpa: e.target.value })} />
                  <input placeholder="GitHub URL" value={form.githubUrl || ''} onChange={e => setForm({ ...form, githubUrl: e.target.value })} />
                  <input placeholder="LinkedIn URL" value={form.linkedinUrl || ''} onChange={e => setForm({ ...form, linkedinUrl: e.target.value })} />
                  <div style={{ display: 'flex', flexDirection: 'column', gap: 6, gridColumn: '1 / -1' }}>
                    <label style={{ fontSize: '0.85rem', color: 'var(--text-muted)' }}>Resume</label>
                    {form.resumeUrl ? (
                      <div style={{ display: 'flex', alignItems: 'center', gap: 12, padding: '12px 16px', background: 'rgba(255,255,255,0.03)', borderRadius: 8, border: '1px solid rgba(255,255,255,0.1)', width: 'fit-content' }}>
                        <a href={form.resumeUrl} target="_blank" rel="noreferrer" style={{ fontSize: '0.9rem', color: 'var(--primary)', textDecoration: 'none', display: 'flex', alignItems: 'center', gap: 8 }}>
                          <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"></path><polyline points="14 2 14 8 20 8"></polyline><line x1="16" y1="13" x2="8" y2="13"></line><line x1="16" y1="17" x2="8" y2="17"></line><polyline points="10 9 9 9 8 9"></polyline></svg>
                          View Document
                        </a>
                        <button 
                          type="button"
                          onClick={() => setForm({ ...form, resumeUrl: '' })}
                          style={{ background: 'transparent', border: 'none', color: 'var(--accent-red)', cursor: 'pointer', display: 'flex', alignItems: 'center', marginLeft: 16 }}
                          title="Delete Resume"
                        >
                          <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M3 6h18"></path><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"></path></svg>
                        </button>
                      </div>
                    ) : (
                      <div style={{ position: 'relative', width: 'fit-content' }}>
                        <button type="button" className="btn btn-secondary" style={{ display: 'flex', alignItems: 'center', gap: 8, pointerEvents: 'none' }}>
                           <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"></path><polyline points="17 8 12 3 7 8"></polyline><line x1="12" y1="3" x2="12" y2="15"></line></svg>
                           Upload Resume (PDF)
                        </button>
                        <input type="file" accept=".pdf" onChange={async e => {
                          const file = e.target.files[0];
                          if (!file) return;
                          const formData = new FormData();
                          formData.append('resume', file);
                          try {
                            const res = await client.post('/upload/resume', formData, { headers: { 'Content-Type': 'multipart/form-data' } });
                            setForm({ ...form, resumeUrl: res.data.data.url });
                            setMsg('Resume uploaded successfully! Click Save Profile to apply changes.');
                          } catch (err) {
                            setMsg(err.response?.data?.error?.message || 'Resume upload failed');
                          }
                        }} style={{ opacity: 0, position: 'absolute', top: 0, left: 0, width: '100%', height: '100%', cursor: 'pointer' }} />
                      </div>
                    )}
                  </div>
                </div>
                <textarea placeholder="Bio" value={form.bio || ''} onChange={e => setForm({ ...form, bio: e.target.value })} rows={3} />
                <div>
                  <label style={{ fontSize: '0.85rem', color: 'var(--text-muted)', marginBottom: 6, display: 'block' }}>Skills</label>
                  <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6, marginBottom: 8 }}>
                    {skills.map((sk, i) => (
                      <span key={i} className="badge badge-submitted" style={{ cursor: 'pointer' }} onClick={() => removeSkill(i)}>
                        {typeof sk === 'string' ? sk : sk.name} ✕
                      </span>
                    ))}
                  </div>
                  <div style={{ display: 'flex', gap: 8 }}>
                    <input placeholder="Add skill (e.g. React)" value={skillInput} onChange={e => setSkillInput(e.target.value)} onKeyDown={e => e.key === 'Enter' && (e.preventDefault(), addSkill())} />
                    <button className="btn btn-secondary" type="button" onClick={addSkill}>Add</button>
                  </div>
                </div>
                <button className="btn btn-primary" onClick={saveProfile}>Save Profile</button>
              </div>
            ) : (
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 16 }}>
                {[
                  ['Name', profile.name], ['College', profile.college], ['Branch', profile.branch],
                  ['Graduation', profile.graduationYear], ['CGPA', profile.cgpa], ['GitHub', profile.githubUrl],
                  ['LinkedIn', profile.linkedinUrl],
                ].map(([label, val]) => (
                  <div key={label}>
                    <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)', textTransform: 'uppercase', letterSpacing: 1 }}>{label}</div>
                    <div style={{ fontWeight: 500, marginTop: 2, wordBreak: 'break-all' }}>
                      {(label === 'GitHub' || label === 'LinkedIn') && val ? (
                        <a href={val.startsWith('http') ? val : `https://${val}`} target="_blank" rel="noreferrer" style={{ color: 'var(--primary)', textDecoration: 'underline' }}>
                          {val}
                        </a>
                      ) : (
                        val || '—'
                      )}
                    </div>
                  </div>
                ))}
                <div style={{ gridColumn: '1 / -1' }}>
                  <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)', textTransform: 'uppercase', letterSpacing: 1 }}>Bio</div>
                  <div style={{ fontWeight: 500, marginTop: 2 }}>{profile.bio || '—'}</div>
                </div>
                <div style={{ gridColumn: '1 / -1' }}>
                  <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)', textTransform: 'uppercase', letterSpacing: 1, marginBottom: 6 }}>Skills</div>
                  <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
                    {skills.length > 0 ? skills.map((sk, i) => (
                      <span key={i} className="badge badge-shortlisted">{typeof sk === 'string' ? sk : sk.name}</span>
                    )) : <span style={{ color: 'var(--text-dark)' }}>No skills added yet</span>}
                  </div>
                </div>
                
                <div style={{ gridColumn: '1 / -1', marginTop: 12 }}>
                  <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)', textTransform: 'uppercase', letterSpacing: 1, marginBottom: 8 }}>Resume</div>
                  {profile.resumeUrl ? (
                    <div style={{ display: 'flex', alignItems: 'center', gap: 12, padding: '12px 16px', background: 'rgba(255,255,255,0.03)', border: '1px solid rgba(255,255,255,0.1)', borderRadius: 8, width: 'fit-content' }}>
                      <div style={{ color: 'var(--accent-red)' }}>
                        <svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"></path><polyline points="14 2 14 8 20 8"></polyline><line x1="16" y1="13" x2="8" y2="13"></line><line x1="16" y1="17" x2="8" y2="17"></line><polyline points="10 9 9 9 8 9"></polyline></svg>
                      </div>
                      <div>
                        <div style={{ fontWeight: 500 }}>Resume.pdf</div>
                        <a href={profile.resumeUrl} target="_blank" rel="noreferrer" style={{ fontSize: '0.85rem', color: 'var(--primary)', textDecoration: 'none', fontWeight: 600 }}>View Document ↗</a>
                      </div>
                    </div>
                  ) : (
                    <div style={{ fontWeight: 500, color: 'var(--text-dark)' }}>No resume uploaded yet. Edit profile to upload one.</div>
                  )}
                </div>
              </div>
            )}
          </div>
        )}

        {/* Jobs Tab */}
        {tab === 'jobs' && (
          <div>
            <h2 style={{ marginBottom: 16 }}>Matched Job Listings</h2>
            {jobs.length === 0 && <p style={{ color: 'var(--text-muted)' }}>No active job listings found.</p>}
            {jobs.map(job => (
              <div key={job._id} className="glass-panel" style={{ marginBottom: 16 }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
                  <div style={{ flex: 1 }}>
                    <h3 style={{ fontSize: '1.1rem' }}>{job.title}</h3>
                    <p style={{ color: 'var(--text-muted)', fontSize: '0.85rem', marginTop: 4 }}>{job.companyId?.companyName}</p>
                    <p style={{ color: 'var(--text-dark)', fontSize: '0.85rem', marginTop: 8 }}>{job.description?.slice(0, 150)}...</p>
                    <div style={{ display: 'flex', gap: 16, marginTop: 12, flexWrap: 'wrap' }}>
                      <span style={{ display: 'flex', alignItems: 'center', gap: 4, color: 'var(--text-muted)', fontSize: '0.85rem' }}><MapPin size={14} /> {job.location}</span>
                      {job.stipend && <span style={{ display: 'flex', alignItems: 'center', gap: 4, color: 'var(--text-muted)', fontSize: '0.85rem' }}><DollarSign size={14} /> ₹{job.stipend}/mo</span>}
                      <span style={{ display: 'flex', alignItems: 'center', gap: 4, color: 'var(--text-muted)', fontSize: '0.85rem' }}><Clock size={14} /> {new Date(job.applicationDeadline).toLocaleDateString()}</span>
                    </div>
                    {job.matchBreakdown && (
                      <div style={{ marginTop: 12, display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                        {Object.entries(job.matchBreakdown).map(([k, v]) => (
                          <span key={k} style={{ fontSize: '0.75rem', color: 'var(--text-muted)', background: 'rgba(255,255,255,0.04)', padding: '3px 8px', borderRadius: 6 }}>
                            {k}: {v}
                          </span>
                        ))}
                      </div>
                    )}
                  </div>
                  <div style={{ textAlign: 'center', marginLeft: 16 }}>
                    <div className="match-score-indicator" style={{ background: `conic-gradient(${scoreColor(job.matchScore)} ${job.matchScore * 3.6}deg, rgba(255,255,255,0.05) 0deg)` }}>
                      <div style={{ width: 50, height: 50, borderRadius: '50%', background: 'var(--bg-secondary)', display: 'flex', alignItems: 'center', justifyContent: 'center', fontWeight: 800, color: scoreColor(job.matchScore) }}>
                        {job.matchScore}
                      </div>
                    </div>
                    <div style={{ fontSize: '0.7rem', color: 'var(--text-dark)', marginTop: 4 }}>MATCH</div>
                    <button className="btn btn-primary" style={{ marginTop: 10, fontSize: '0.85rem', padding: '8px 16px' }} onClick={() => applyJob(job._id)}>Apply</button>
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}

        {/* Applications Tab */}
        {tab === 'applications' && (
          <div>
            <h2 style={{ marginBottom: 16 }}>My Applications</h2>
            {apps.length === 0 && <p style={{ color: 'var(--text-muted)' }}>No applications yet.</p>}
            {apps.map(app => (
              <div key={app._id} className="item-card">
                <div>
                  <div style={{ fontWeight: 600 }}>{app.jobId?.title || 'Job'}</div>
                  <div style={{ fontSize: '0.85rem', color: 'var(--text-muted)' }}>{app.jobId?.companyId?.companyName}</div>
                  <div style={{ marginTop: 6, display: 'flex', gap: 8, alignItems: 'center' }}>
                    <span className={`badge ${statusBadge(app.status)}`}>{app.withdrawn ? 'Withdrawn' : app.status?.replace('_', ' ')}</span>
                    <span style={{ fontSize: '0.8rem', color: 'var(--text-dark)' }}>Score: {app.matchScore}</span>
                  </div>
                </div>
                {app.status === 'submitted' && !app.withdrawn && (
                  <button className="btn btn-danger" style={{ fontSize: '0.8rem', padding: '6px 14px' }} onClick={() => withdrawApp(app._id)}>Withdraw</button>
                )}
              </div>
            ))}
          </div>
        )}

        {/* Notifications Tab */}
        {tab === 'notifications' && (
          <div>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 16 }}>
              <h2>Notifications</h2>
              <button className="btn btn-secondary" onClick={markAllRead} style={{ fontSize: '0.85rem' }}>Mark All Read</button>
            </div>
            {notifs.length === 0 && <p style={{ color: 'var(--text-muted)' }}>No notifications.</p>}
            {notifs.map(n => (
              <div key={n._id} className="item-card" onClick={() => !n.isRead && markRead(n._id)}
                style={{ cursor: 'pointer', borderLeft: n.isRead ? '3px solid transparent' : '3px solid var(--primary)' }}>
                <div>
                  <div style={{ fontWeight: n.isRead ? 400 : 600, fontSize: '0.9rem' }}>{n.message}</div>
                  <div style={{ fontSize: '0.75rem', color: 'var(--text-dark)', marginTop: 4 }}>{new Date(n.createdAt).toLocaleString()}</div>
                </div>
                {!n.isRead && <span className="badge badge-submitted">New</span>}
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}