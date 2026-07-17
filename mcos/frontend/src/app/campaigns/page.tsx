"use client";

import { Button } from "@/components/ui/button"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { Textarea } from "@/components/ui/textarea"

export default function CampaignStudio() {
  return (
    <div className="p-10 max-w-6xl mx-auto flex h-full gap-8">
      
      {/* Left Column: Campaigns List (Inbox style) */}
      <div className="w-1/3 flex flex-col gap-4">
        <h2 className="text-xl font-semibold">Pending Review</h2>
        
        <div className="bg-white border border-slate-200 rounded-xl p-4 cursor-pointer hover:border-blue-500 shadow-sm transition-colors">
          <div className="text-xs font-semibold text-blue-600 mb-1 uppercase tracking-wider">Event Campaign</div>
          <div className="font-bold text-lg mb-1">Black Friday Sale 2023</div>
          <p className="text-sm text-slate-500 line-clamp-2">Promoting our enterprise tier discounts...</p>
        </div>
        
        <div className="bg-white border border-slate-200 rounded-xl p-4 cursor-pointer hover:border-blue-500 shadow-sm opacity-60">
          <div className="text-xs font-semibold text-purple-600 mb-1 uppercase tracking-wider">Auto Discovery</div>
          <div className="font-bold text-lg mb-1">API Webhooks Feature</div>
          <p className="text-sm text-slate-500 line-clamp-2">Highlighting our new real-time webhooks...</p>
        </div>
      </div>

      {/* Right Column: Editor Studio */}
      <div className="w-2/3 bg-white border border-slate-200 rounded-xl shadow-sm flex flex-col overflow-hidden">
        <div className="p-6 border-b border-slate-100 flex justify-between items-center bg-slate-50">
          <div>
            <h2 className="text-xl font-bold">Black Friday Sale 2023</h2>
            <p className="text-sm text-slate-500">Targeting Enterprise CTOs</p>
          </div>
          <div className="flex gap-2">
            <Button variant="outline" className="text-red-600 border-red-200 hover:bg-red-50">Reject</Button>
            <Button>Approve & Schedule</Button>
          </div>
        </div>
        
        <div className="p-6 flex-1 overflow-auto">
          <Tabs defaultValue="linkedin" className="w-full">
            <TabsList className="mb-6">
              <TabsTrigger value="linkedin">LinkedIn</TabsTrigger>
              <TabsTrigger value="twitter">X (Twitter)</TabsTrigger>
              <TabsTrigger value="email">Email</TabsTrigger>
              <TabsTrigger value="strategy">AI Strategy</TabsTrigger>
            </TabsList>
            
            <TabsContent value="linkedin" className="space-y-6">
              <div>
                <div className="text-sm font-medium mb-2 text-slate-700">Post Copy</div>
                <Textarea className="min-h-[200px] text-base" defaultValue="Enterprise trading requires speed. This Black Friday, upgrade your infrastructure with 50% off..." />
              </div>
              
              <div>
                <div className="flex justify-between items-center mb-2">
                  <div className="text-sm font-medium text-slate-700">Generated Creative</div>
                  <Button variant="outline" size="sm">Edit Prompt</Button>
                </div>
                <div className="aspect-square bg-slate-100 rounded-lg border border-slate-200 flex items-center justify-center text-slate-400">
                  [ Image Preview Placeholder ]
                </div>
              </div>
            </TabsContent>
            
            <TabsContent value="strategy">
              <div className="prose prose-sm text-slate-600">
                <h3 className="text-black">Why AI chose this angle</h3>
                <p>Based on the provided event details and the knowledge document <code>pricing.md</code>, the core differentiator is infrastructure speed. The tone is set to professional to match historical assets.</p>
                
                <h3 className="text-black">Schedule Suggestions</h3>
                <ul>
                  <li><strong>LinkedIn:</strong> Nov 20, 9:00 AM (Build anticipation)</li>
                  <li><strong>Twitter:</strong> Nov 24, 10:00 AM (Day of sale)</li>
                </ul>
              </div>
            </TabsContent>
          </Tabs>
        </div>
      </div>
      
    </div>
  )
}
