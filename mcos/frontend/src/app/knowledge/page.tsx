import { Button } from "@/components/ui/button"

export default function KnowledgeBase() {
  return (
    <div className="p-10 max-w-5xl mx-auto">
      <div className="flex justify-between items-center mb-10">
        <div>
          <h1 className="text-3xl font-semibold mb-2">Knowledge Base</h1>
          <p className="text-slate-500">Upload product documents, guides, and text to teach the AI.</p>
        </div>
        <Button>Upload Document</Button>
      </div>

      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
        <table className="w-full text-sm text-left">
          <thead className="bg-slate-50 text-slate-500 border-b border-slate-200">
            <tr>
              <th className="px-6 py-4 font-medium">Filename</th>
              <th className="px-6 py-4 font-medium">Status</th>
              <th className="px-6 py-4 font-medium">Date Uploaded</th>
            </tr>
          </thead>
          <tbody>
            <tr className="border-b border-slate-100 last:border-0">
              <td className="px-6 py-4 font-medium">product_features_v2.md</td>
              <td className="px-6 py-4"><span className="px-2 py-1 bg-green-100 text-green-700 rounded text-xs font-medium">Ingested</span></td>
              <td className="px-6 py-4 text-slate-500">Oct 24, 2023</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  )
}
