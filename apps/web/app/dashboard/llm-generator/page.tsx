'use client'

import { LLMContentGenerator } from '@/components/dashboard/llm-content-generator'

export default function LLMGeneratorPage() {
  return (
    <div className="container mx-auto py-6">
      <div className="mb-6">
        <h1 className="text-2xl font-bold">Gerador de Conteúdo AI</h1>
        <p className="text-muted-foreground">
          Use seus provedores LLM configurados para gerar scripts, títulos e ideias para seus vídeos
        </p>
      </div>
      
      <LLMContentGenerator 
        niche="Tecnologia" 
        subniche="Programação"
        onContentGenerated={(type, content) => {
          console.log(`Conteúdo gerado: ${type}`, content)
        }}
      />
    </div>
  )
}
