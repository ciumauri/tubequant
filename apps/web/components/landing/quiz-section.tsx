'use client';

import { useState } from 'react';
import { CheckCircle, ArrowRight, Users, TrendingUp, Target } from 'lucide-react';

export function QuizSection() {
  const [currentStep, setCurrentStep] = useState(0);
  const [answers, setAnswers] = useState({});
  const [email, setEmail] = useState('');

  const questions = [
    {
      id: 'channel_goal',
      question: 'Qual é o seu rumo?',
      subtitle: 'O que você quer alcançar com seu canal?',
      options: [
        { value: 'monetization', label: 'Rumo definido: Monetização' },
        { value: 'growth', label: 'Rumo definido: Crescimento' },
        { value: 'community', label: 'Rumo definido: Comunidade' },
        { value: 'brand', label: 'Rumo definido: Marca pessoal' },
        { value: 'exploring', label: 'Ainda explorando opções' },
      ],
    },
    {
      id: 'experience',
      question: 'Como você descreveria seu nível como criador hoje?',
      subtitle: 'Seja honesto - isso nos ajuda a personalizar sua experiência',
      options: [
        { value: 'beginner', label: 'Iniciante: Começando agora' },
        { value: 'intermediate', label: 'Intermediário: Já tenho algum conteúdo' },
        { value: 'advanced', label: 'Avançado: Canal estabelecido' },
        { value: 'professional', label: 'Profissional: Vivo disso' },
      ],
    },
    {
      id: 'tools',
      question: 'Você já usa alguma ferramenta de análise?',
      subtitle: 'Isso nos ajuda a entender seu contexto atual',
      options: [
        { value: 'youtube_studio', label: 'Apenas YouTube Studio' },
        { value: 'other_tools', label: 'Outras ferramentas pagas' },
        { value: 'spreadsheets', label: 'Planilhas/manual' },
        { value: 'none', label: 'Nenhuma ferramenta' },
      ],
    },
    {
      id: 'challenge',
      question: 'O que mais te atrapalha hoje?',
      subtitle: 'Identificar o problema é o primeiro passo para resolvê-lo',
      options: [
        { value: 'growth', label: 'Crescimento lento' },
        { value: 'monetization', label: 'Dificuldade em monetizar' },
        { value: 'content', label: 'Ideias de conteúdo' },
        { value: 'consistency', label: 'Manter constância' },
        { value: 'algorithm', label: 'Entender algoritmo' },
      ],
    },
  ];

  const handleAnswer = (questionId: string, value: string) => {
    setAnswers((prev) => ({ ...prev, [questionId]: value }));

    if (currentStep < questions.length - 1) {
      setCurrentStep(currentStep + 1);
    }
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    // Aqui você enviaria os dados para sua API
    console.log('Respostas:', { ...answers, email });
    alert('Obrigado! Vamos analisar suas respostas e entrar em contato.');
  };

  const progress = ((currentStep + 1) / questions.length) * 100;

  if (currentStep >= questions.length) {
    return (
      <section id="quiz" className="py-20 bg-background">
        <div className="max-w-2xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="text-center">
            <div className="inline-flex items-center justify-center w-16 h-16 bg-green-500/10 rounded-full mb-6">
              <CheckCircle className="w-8 h-8 text-green-500" />
            </div>
            <h2 className="text-3xl font-bold text-foreground mb-4">Obrigado de verdade.</h2>
            <p className="text-xl text-muted-foreground mb-8">
              Suas respostas nos ajudam a construir a melhor ferramenta para você.
            </p>

            {/* Email Capture */}
            <form onSubmit={handleSubmit} className="max-w-md mx-auto">
              <div className="bg-card rounded-xl p-6 border shadow-lg">
                <h3 className="text-lg font-semibold text-foreground mb-2">
                  Receba sua análise personalizada
                </h3>
                <p className="text-sm text-muted-foreground mb-4">
                  Deixe seu email e enviaremos insights baseados nas suas respostas
                </p>
                <div className="flex gap-2">
                  <input
                    type="email"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="seu@email.com"
                    required
                    className="flex-1 px-4 py-2 border border-input rounded-lg bg-background text-foreground placeholder:text-muted-foreground focus:ring-2 focus:ring-ring focus:border-transparent outline-none"
                  />
                  <button
                    type="submit"
                    className="px-6 py-2 bg-brand text-white font-medium rounded-lg hover:bg-brand/90 transition-colors"
                  >
                    Enviar
                  </button>
                </div>
              </div>
            </form>
          </div>
        </div>
      </section>
    );
  }

  const currentQuestion = questions[currentStep];

  return (
    <section id="quiz" className="py-20 bg-background">
      <div className="max-w-4xl mx-auto px-4 sm:px-6 lg:px-8">
        {/* Header */}
        <div className="text-center mb-12">
          <h2 className="text-3xl sm:text-4xl font-bold text-foreground mb-4">
            Seja dono do seu
            <span className="text-brand"> rumo.</span>
          </h2>
          <p className="text-xl text-muted-foreground max-w-2xl mx-auto">
            Responda 4 perguntas rápidas e descubra como o TubeQuant pode transformar seu canal
          </p>
        </div>

        {/* Progress Bar */}
        <div className="mb-8">
          <div className="flex items-center justify-between text-sm text-muted-foreground mb-2">
            <span>
              Pergunta {currentStep + 1} de {questions.length}
            </span>
            <span>{Math.round(progress)}%</span>
          </div>
          <div className="w-full bg-surface rounded-full h-2">
            <div
              className="bg-brand h-2 rounded-full transition-all duration-300"
              style={{ width: `${progress}%` }}
            ></div>
          </div>
        </div>

        {/* Question Card */}
        <div className="bg-card rounded-2xl p-8 border shadow-lg">
          <div className="text-center mb-8">
            <h3 className="text-2xl font-bold text-foreground mb-2">{currentQuestion.question}</h3>
            <p className="text-muted-foreground">{currentQuestion.subtitle}</p>
          </div>

          {/* Options */}
          <div className="space-y-3">
            {currentQuestion.options.map((option, index) => (
              <button
                key={option.value}
                onClick={() => handleAnswer(currentQuestion.id, option.value)}
                className="w-full text-left p-4 rounded-lg border border-border hover:border-brand hover:bg-brand/5 transition-all duration-200 group"
              >
                <div className="flex items-center justify-between">
                  <span className="text-foreground group-hover:text-brand">{option.label}</span>
                  <ArrowRight className="w-4 h-4 text-muted-foreground group-hover:text-brand opacity-0 group-hover:opacity-100 transition-all" />
                </div>
              </button>
            ))}
          </div>
        </div>

        {/* Navigation */}
        {currentStep > 0 && (
          <div className="text-center mt-6">
            <button
              onClick={() => setCurrentStep(currentStep - 1)}
              className="text-muted-foreground hover:text-foreground transition-colors"
            >
              ← Voltar
            </button>
          </div>
        )}
      </div>
    </section>
  );
}
