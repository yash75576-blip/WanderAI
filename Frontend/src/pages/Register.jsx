import { useState } from 'react';
import { useNavigate, Link } from 'react-router-dom';
import client from '../api/client';
import { UserPlus, Building2, GraduationCap, KeyRound } from 'lucide-react';

export default function Register() {
  const [mode, setMode] = useState('student');
  const [step, setStep] = useState('form'); // form | otp | done
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const navigate = useNavigate();

  // Student fields
  const [sEmail, setSEmail] = useState('');
  const [sPassword, setSPassword] = useState('');
  const [sName, setSName] = useState('');
  const [sCollege, setSCollege] = useState('');
  const [sBranch, setSBranch] = useState('');
  const [sGradYear, setSGradYear] = useState('');
  const [sCgpa, setSCgpa] = useState('');
  const [otp, setOtp] = useState('');
  const [devOtp, setDevOtp] = useState('');

  // Company fields
  const [cEmail, setCEmail] = useState('');
  const [cPassword, setCPassword] = useState('');
  const [cName, setCName] = useState('');
  const [cDesc, setCDesc] = useState('');
  const [cWebsite, setCWebsite] = useState('');

  const handleStudentRegister = async (e) => {
    e.preventDefault();
    setError(''); setLoading(true);
    try {
      const res = await client.post('/auth/register/student', {
        email: sEmail, password: sPassword, name: sName,
        college: sCollege, branch: sBranch,
        graduationYear: sGradYear ? parseInt(sGradYear) : undefined,
        cgpa: sCgpa ? parseFloat(sCgpa) : undefined
      });
      setDevOtp(res.data.data.devOtp || '');
      setStep('otp');
    } catch (err) {
      setError(err.response?.data?.error?.message || err.message);
    } finally { setLoading(false); }
  };

  const handleVerifyOtp = async (e) => {
    e.preventDefault();
    setError(''); setLoading(true);
    try {
      await client.post('/auth/verify-otp', { email: sEmail, otp });
      setStep('done');
    } catch (err) {
      setError(err.response?.data?.error?.message || 'OTP verification failed');
    } finally { setLoading(false); }
  };

  const handleCompanyRegister = async (e) => {
    e.preventDefault();
    setError(''); setLoading(true);
    try {
      await client.post('/auth/register/company', {
        email: cEmail, password: cPassword, companyName: cName,
        description: cDesc, website: cWebsite
      });
      setStep('done');
    } catch (err) {
      setError(err.response?.data?.error?.message || err.message);
    } finally { setLoading(false); }
  };

  if (step === 'done') {
    return (
      <div style={{ minHeight: '100vh', display: 'flex', alignItems: 'center', justifyContent: 'center', padding: 24 }}>
        <div className="glass-panel" style={{ maxWidth: 440, width: '100%', textAlign: 'center' }}>
          <div style={{ fontSize: 48, marginBottom: 16 }}>🎉</div>
          <h2>Registration Successful!</h2>
          <p style={{ color: 'var(--text-muted)', margin: '12px 0 24px' }}>
            {mode === 'student'
              ? 'Your email has been verified. You can now log in.'
              : 'Your company registration is pending approval. Use the demo account to test.'}
          </p>
          <button className="btn btn-primary" onClick={() => navigate('/login')} style={{ width: '100%' }}>
            Go to Login
          </button>
        </div>
      </div>
    );
  }

  if (step === 'otp') {
    return (
      <div style={{ minHeight: '100vh', display: 'flex', alignItems: 'center', justifyContent: 'center', padding: 24 }}>
        <div className="glass-panel" style={{ maxWidth: 440, width: '100%' }}>
          <div style={{ textAlign: 'center', marginBottom: 20 }}>
            <KeyRound size={40} style={{ color: 'var(--primary)' }} />
            <h2 style={{ marginTop: 12 }}>Verify Your Email</h2>
            <p style={{ color: 'var(--text-muted)', fontSize: '0.9rem', marginTop: 6 }}>
              Enter the 6-digit OTP sent to <strong style={{ color: 'var(--accent-cyan)' }}>{sEmail}</strong>
            </p>
          </div>
          <p style={{ fontSize: '0.85rem', color: 'var(--text-muted)', marginBottom: 20 }}>
            Please check your inbox (and spam folder) for the verification code.
          </p>
          {error && (
            <div style={{ background: 'rgba(239,68,68,0.12)', border: '1px solid rgba(239,68,68,0.3)', borderRadius: 10, padding: '10px 14px', marginBottom: 16, color: '#fca5a5', fontSize: '0.9rem' }}>
              {error}
            </div>
          )}
          <form onSubmit={handleVerifyOtp} style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
            <input placeholder="Enter 6-digit OTP" value={otp} onChange={e => setOtp(e.target.value)} required
              style={{ textAlign: 'center', fontSize: '1.3rem', letterSpacing: 8, fontWeight: 700 }} />
            <button className="btn btn-primary" type="submit" disabled={loading} style={{ width: '100%' }}>
              {loading ? 'Verifying...' : 'Verify OTP'}
            </button>
          </form>
        </div>
      </div>
    );
  }

  return (
    <div style={{ minHeight: '100vh', display: 'flex', alignItems: 'center', justifyContent: 'center', padding: 24 }}>
      <div className="glass-panel" style={{ maxWidth: 480, width: '100%' }}>
        <div style={{ textAlign: 'center', marginBottom: 24 }}>
          <h1 style={{ fontSize: '1.8rem', background: 'linear-gradient(135deg, #6366f1, #06b6d4)', WebkitBackgroundClip: 'text', WebkitTextFillColor: 'transparent' }}>
            Create Account
          </h1>
        </div>

        <div style={{ display: 'flex', gap: 6, marginBottom: 24, background: 'rgba(0,0,0,0.2)', borderRadius: 12, padding: 4 }}>
          {[
            { key: 'student', icon: <GraduationCap size={16} />, label: 'Student' },
            { key: 'company', icon: <Building2 size={16} />, label: 'Company' }
          ].map(tab => (
            <button key={tab.key} onClick={() => { setMode(tab.key); setError(''); }}
              style={{
                flex: 1, display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 6,
                padding: '10px 0', borderRadius: 10, border: 'none', cursor: 'pointer', fontSize: '0.85rem', fontWeight: 600,
                background: mode === tab.key ? 'var(--primary)' : 'transparent',
                color: mode === tab.key ? '#fff' : 'var(--text-muted)',
                transition: 'all 0.2s'
              }}
            >
              {tab.icon} {tab.label}
            </button>
          ))}
        </div>

        {error && (
          <div style={{ background: 'rgba(239,68,68,0.12)', border: '1px solid rgba(239,68,68,0.3)', borderRadius: 10, padding: '10px 14px', marginBottom: 16, color: '#fca5a5', fontSize: '0.9rem' }}>
            {error}
          </div>
        )}

        {mode === 'student' ? (
          <form onSubmit={handleStudentRegister} style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
            <input placeholder="Full Name *" value={sName} onChange={e => setSName(e.target.value)} required />
            <input placeholder="College Email (gmail.com allowed for testing) *" type="email" value={sEmail} onChange={e => setSEmail(e.target.value)} required />
            <input placeholder="Password *" type="password" value={sPassword} onChange={e => setSPassword(e.target.value)} required />
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
              <input placeholder="College" value={sCollege} onChange={e => setSCollege(e.target.value)} />
              <input placeholder="Branch (e.g. CSE)" value={sBranch} onChange={e => setSBranch(e.target.value)} />
            </div>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
              <select 
                value={sGradYear} 
                onChange={e => setSGradYear(e.target.value)}
                style={{ 
                  padding: '12px', 
                  borderRadius: '10px', 
                  border: '1px solid rgba(255,255,255,0.1)', 
                  background: 'rgba(0,0,0,0.2)', 
                  color: sGradYear ? '#fff' : 'var(--text-muted)',
                  fontSize: '0.95rem'
                }}
              >
                <option value="" disabled>Select Year of Study</option>
                <option value="1">1st Year</option>
                <option value="2">2nd Year</option>
                <option value="3">3rd Year</option>
                <option value="4">4th Year</option>
                <option value="5">5th Year</option>
              </select>
              <input 
                placeholder="CGPA (out of 10)" 
                type="text" 
                inputMode="decimal"
                value={sCgpa} 
                onChange={e => {
                  // Only allow numbers and decimal point
                  const val = e.target.value;
                  if (val === '' || /^\d*\.?\d*$/.test(val)) {
                    setSCgpa(val);
                  }
                }} 
              />
            </div>
            <button className="btn btn-primary" type="submit" disabled={loading} style={{ width: '100%', marginTop: 4 }}>
              <UserPlus size={18} /> {loading ? 'Registering...' : 'Register & Get OTP'}
            </button>
          </form>
        ) : (
          <form onSubmit={handleCompanyRegister} style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
            <input placeholder="Company Name *" value={cName} onChange={e => setCName(e.target.value)} required />
            <input placeholder="Corporate Email *" type="email" value={cEmail} onChange={e => setCEmail(e.target.value)} required />
            <input placeholder="Password *" type="password" value={cPassword} onChange={e => setCPassword(e.target.value)} required />
            <textarea placeholder="Company Description" value={cDesc} onChange={e => setCDesc(e.target.value)} rows={3} />
            <input placeholder="Website URL" value={cWebsite} onChange={e => setCWebsite(e.target.value)} />
            <button className="btn btn-primary" type="submit" disabled={loading} style={{ width: '100%', marginTop: 4 }}>
              <UserPlus size={18} /> {loading ? 'Registering...' : 'Register Company'}
            </button>
          </form>
        )}

        <div style={{ textAlign: 'center', marginTop: 20, color: 'var(--text-muted)', fontSize: '0.9rem' }}>
          Already have an account?{' '}
          <Link to="/login" style={{ color: 'var(--primary)', textDecoration: 'none', fontWeight: 600 }}>Sign In</Link>
        </div>
      </div>
    </div>
  );
}