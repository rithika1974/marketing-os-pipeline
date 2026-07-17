import { Button } from "@/components/ui/button"

export default function ConnectedAccounts() {
  return (
    <div className="p-10 max-w-3xl mx-auto">
      <h1 className="text-3xl font-semibold mb-2">Social Accounts</h1>
      <p className="text-slate-500 mb-10">Connect official company accounts for automatic publishing. Managed securely via OAuth.</p>
      
      <div className="space-y-4">
        {/* LinkedIn Card */}
        <div className="bg-white p-6 rounded-xl border border-slate-200 shadow-sm flex items-center justify-between">
          <div className="flex items-center gap-4">
            <div className="w-12 h-12 bg-[#0A66C2] rounded flex items-center justify-center text-white font-bold text-xl">in</div>
            <div>
              <h3 className="font-bold text-lg">LinkedIn Company Page</h3>
              <div className="flex items-center gap-2 mt-1">
                <div className="w-2 h-2 rounded-full bg-green-500"></div>
                <span className="text-sm text-slate-500">Connected: ABC Technologies</span>
              </div>
            </div>
          </div>
          <Button variant="outline" className="text-red-600 hover:bg-red-50 hover:text-red-700 border-red-200">Disconnect</Button>
        </div>

        {/* Twitter Card */}
        <div className="bg-white p-6 rounded-xl border border-slate-200 shadow-sm flex items-center justify-between">
          <div className="flex items-center gap-4">
            <div className="w-12 h-12 bg-black rounded flex items-center justify-center text-white font-bold text-xl">X</div>
            <div>
              <h3 className="font-bold text-lg">X (Twitter)</h3>
              <div className="flex items-center gap-2 mt-1">
                <div className="w-2 h-2 rounded-full bg-slate-300"></div>
                <span className="text-sm text-slate-500">Not Connected</span>
              </div>
            </div>
          </div>
          <Button>Connect Account</Button>
        </div>
      </div>
    </div>
  )
}
