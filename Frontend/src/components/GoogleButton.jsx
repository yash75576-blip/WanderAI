import { useEffect, useRef, useState } from 'react';
import { getGoogleClientId } from '../api/wanderai';

const SCRIPT = 'https://accounts.google.com/gsi/client';
let library = null; // the loading script, shared by every visit to the page
let started = false;
let receive = () => {};

function loadGoogle() {
  library ??= new Promise((resolve, reject) => {
    const script = document.createElement('script');
    script.src = SCRIPT;
    script.async = true;
    const fail = () => {
      library = null; // allow another try
      script.remove();
      reject(new Error('Google sign-in could not be loaded'));
    };
    script.onerror = fail;
    // A blocker can replace the script with an empty one.
    script.onload = () => (window.google?.accounts?.id ? resolve(window.google.accounts.id) : fail());
    document.head.append(script);
  });
  return library;
}

/** Google's own button. Shows nothing, and contacts nobody, unless the server has a Google client ID. */
export default function GoogleButton({ onCredential }) {
  const holder = useRef(null);
  const [clientId, setClientId] = useState(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    receive = onCredential;
  }, [onCredential]);

  useEffect(() => {
    let gone = false;
    getGoogleClientId().catch(() => null).then((id) => { if (!gone) setClientId(id); });
    return () => { gone = true; };
  }, []);

  // Runs after the holder below is on the page. On a second visit the script is already loaded, so it is ready at once.
  useEffect(() => {
    if (!clientId) return undefined;
    let gone = false;
    loadGoogle().then((google) => {
      if (gone) return;
      if (!started) {
        google.initialize({ client_id: clientId, callback: ({ credential }) => receive(credential) });
        started = true;
      }
      google.renderButton(holder.current, {
        theme: 'outline', size: 'large', text: 'continue_with', shape: 'rectangular',
        width: Math.min(400, holder.current.offsetWidth),
      });
    }).catch(() => { if (!gone) setFailed(true); });
    return () => { gone = true; };
  }, [clientId]);

  if (!clientId) return null;
  return (
    <div className="mt-6">
      <div className="flex items-center gap-4 text-xs text-gray-400 mb-6">
        <span className="h-px flex-1 bg-gray-200" /> or <span className="h-px flex-1 bg-gray-200" />
      </div>
      {failed
        ? <p className="text-sm text-center text-gray-500">Google sign-in could not be loaded. Reload the page to try again, or use your email.</p>
        : <div ref={holder} className="flex justify-center min-h-11" />}
    </div>
  );
}
