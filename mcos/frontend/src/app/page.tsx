export default function Home() {
  return (
    <div className="p-10 max-w-5xl mx-auto">
      <h1 className="text-3xl font-semibold mb-2">Welcome to MCOS</h1>
      <p className="text-slate-500 mb-10">Your autonomous marketing engine is running.</p>
      
      <div className="grid grid-cols-3 gap-6">
        <div className="bg-white p-6 rounded-xl border border-slate-200 shadow-sm">
          <div className="text-sm font-medium text-slate-500">Active Campaigns</div>
          <div className="text-3xl font-bold mt-2">12</div>
        </div>
        <div className="bg-white p-6 rounded-xl border border-slate-200 shadow-sm">
          <div className="text-sm font-medium text-slate-500">Pending Review</div>
          <div className="text-3xl font-bold mt-2 text-amber-600">3</div>
        </div>
        <div className="bg-white p-6 rounded-xl border border-slate-200 shadow-sm">
          <div className="text-sm font-medium text-slate-500">Published This Week</div>
          <div className="text-3xl font-bold mt-2 text-blue-600">8</div>
        </div>
      </div>
    </div>
  );
}
