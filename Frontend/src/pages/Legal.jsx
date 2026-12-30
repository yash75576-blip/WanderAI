import { Link } from 'react-router-dom';
import { ArrowLeft } from 'lucide-react';

const ISSUES = 'https://github.com/yash75576-blip/WanderAI/issues';

function Page({ title, intro, children }) {
  return (
    <div className="min-h-screen bg-[#FDFBF7] text-[#1E3B34] px-5 sm:px-6 py-6 md:py-20">
      <main className="max-w-2xl mx-auto">
        <Link to="/" className="inline-flex items-center gap-2 text-sm text-gray-500 hover:text-[#1E3B34] py-2 mb-8 md:mb-12">
          <ArrowLeft size={16} /> Back to WanderAI
        </Link>
        <h1 className="text-4xl md:text-5xl font-serif tracking-tight mb-3">{title}</h1>
        <p className="text-xs text-gray-500 mb-8">Last updated 30 December 2026</p>
        <p className="leading-relaxed mb-10">{intro}</p>
        <div className="space-y-10">{children}</div>
      </main>
    </div>
  );
}

function Section({ title, children }) {
  return (
    <section>
      <h2 className="text-xl font-bold mb-3">{title}</h2>
      <div className="space-y-3 text-sm leading-relaxed text-gray-700 [&_ul]:list-disc [&_ul]:pl-5 [&_ul]:space-y-2 [&_a]:underline [&_a]:underline-offset-4">
        {children}
      </div>
    </section>
  );
}

export function Privacy() {
  return (
    <Page
      title="Privacy policy"
      intro="WanderAI is a personal project that suggests hotels, activities and tour packages, and plans trips day by day. This page says what it stores about you, why, and how to delete it."
    >
      <Section title="What we store">
        <ul>
          <li><strong>Your account:</strong> your name and email address. If you choose a password, we store only a scrambled (hashed) form of it, which cannot be read back.</li>
          <li><strong>Your preferences:</strong> home city, favourite categories and regions, and budget, if you give them.</li>
          <li><strong>What you do here:</strong> the words you type in the search box, the places you open, like, skip or save, and when.</li>
        </ul>
        <p><strong>Trips you save:</strong> the plan, its name and dates, and the names and interests of the people you planned it for. Trips you do not save, and the sentences you type to plan or change one, are not stored.</p>
        <p><strong>Trips you share:</strong> anyone with the link can see the trip's name, dates, places and prices. They cannot see your name, email address, group or interests. The link works until you stop sharing or delete the trip.</p>
      </Section>
      <Section title="What we get from Google">
        <p>If you choose Continue with Google, Google sends us your name, email address, profile picture and a number that identifies your Google account. We store the name, email address and number, and use them only to create your account and sign you in. We do not store the picture.</p>
        <p>We never see your Google password, and we cannot read your Gmail, contacts, calendar or files.</p>
        <p>Google's sign-in button loads from Google on the sign-in and sign-up pages, so Google can see that you visited them. Google's own <a href="https://policies.google.com/privacy" target="_blank" rel="noreferrer">privacy policy</a> covers that.</p>
      </Section>
      <Section title="How we use it">
        <p>We use your data to run your account and to choose and explain suggestions for you. The suggestions come from models that run on our own server. Your data is not sent to any outside AI service.</p>
        <p>The suggestion model first learned from a made-up dataset. If you have an account, what you like, save and skip, with your home city and favourite categories, may also be used on our own server to improve it for everyone. It never uses your name or email address. Demo accounts are left out. After you delete your account your choices are not used again, but a model that already learned from them may stay in use.</p>
        <p>We do not sell your data, show ads or use tracking tools.</p>
      </Section>
      <Section title="Who else handles it">
        <ul>
          <li><a href="https://render.com/privacy" target="_blank" rel="noreferrer">Render</a> runs the website and server, in Singapore. Like most hosts, it can record technical details of visits, such as your IP address.</li>
          <li><a href="https://neon.com/privacy-policy" target="_blank" rel="noreferrer">Neon</a> hosts the database that holds the data listed above.</li>
        </ul>
        <p>We do not share your data with anyone else, unless the law requires it. "View on map" opens OpenStreetMap in a new tab with the place's position, and nothing about your account.</p>
      </Section>
      <Section title="In your browser">
        <p>We keep one sign-in key in your browser's storage. It works for a day and is removed when you sign out. We do not set cookies of our own, but Google's sign-in button may set Google's.</p>
      </Section>
      <Section title="Keeping and deleting your data">
        <p>We keep your data until you delete your account. To do that, sign in, open <Link to="/profile">Saved places</Link> and choose <strong>Delete my account</strong>. This removes your account, preferences, history, saved places and saved trips from the database straight away. The database host may hold backup copies for a short time after that.</p>
        <p>Demo accounts are temporary. They are cleared once they are more than a day old and someone starts another demo.</p>
        <p>If you signed in with Google, you can also remove WanderAI from <a href="https://myaccount.google.com/connections" target="_blank" rel="noreferrer">your Google account's connections</a>.</p>
      </Section>
      <Section title="Questions and changes">
        <p>Ask on the project's <a href={ISSUES} target="_blank" rel="noreferrer">GitHub page</a>. Questions there are public, so please leave out personal details. If this policy changes, the new version and its date will appear on this page.</p>
      </Section>
    </Page>
  );
}

export function Terms() {
  return (
    <Page title="Terms of service" intro="WanderAI is a free personal project that shows how a travel recommender works. By using it, you agree to these terms.">
      <Section title="The places are made up">
        <p>The hotels, activities, tour packages, prices, opening hours and reviews come from a made-up dataset. The cities are real. Do not rely on WanderAI to book or make a real trip. Nothing can be booked or paid for here.</p>
      </Section>
      <Section title="Using the site">
        <p>Use your own name and email address, keep your password private, and do not try to break the site or reach other people's data.</p>
      </Section>
      <Section title="No guarantees">
        <p>The site is provided as it is. It may be slow, wrong, unavailable or taken down at any time, and saved data could be lost. As far as the law allows, its maker is not responsible for losses that come from using it.</p>
      </Section>
      <Section title="Your account">
        <p>You can delete your account at any time from <Link to="/profile">Saved places</Link>. Accounts that misuse the site may be removed. The <Link to="/privacy">privacy policy</Link> says what is stored.</p>
      </Section>
    </Page>
  );
}
