'use client';

import { useState } from 'react';
import { CheckCircle, ArrowRight } from 'lucide-react';
import { t } from '@/lib/i18n/translate';
import { useLocale } from '@/lib/contexts/locale-context';

export function QuizSection() {
  useLocale(); // Force re-render when locale changes
  const [currentStep, setCurrentStep] = useState(0);
  const [answers, setAnswers] = useState({});
  const [email, setEmail] = useState('');

  const questions = [
    {
      id: 'channel_goal',
      question: t('landing.quiz.q1.question', 'Qual é o seu rumo?'),
      subtitle: t('landing.quiz.q1.subtitle', 'O que você quer alcançar com seu canal?'),
      options: [
        {
          value: 'monetization',
          label: t('landing.quiz.q1.options.monetization', 'Rumo definido: Monetização'),
        },
        {
          value: 'growth',
          label: t('landing.quiz.q1.options.growth', 'Rumo definido: Crescimento'),
        },
        {
          value: 'community',
          label: t('landing.quiz.q1.options.community', 'Rumo definido: Comunidade'),
        },
        {
          value: 'brand',
          label: t('landing.quiz.q1.options.brand', 'Rumo definido: Marca pessoal'),
        },
        {
          value: 'exploring',
          label: t('landing.quiz.q1.options.exploring', 'Ainda explorando opções'),
        },
      ],
    },
    {
      id: 'experience',
      question: t('landing.quiz.q2.question', 'Como você descreveria seu nível como criador hoje?'),
      subtitle: t(
        'landing.quiz.q2.subtitle',
        'Seja honesto - isso nos ajuda a personalizar sua experiência'
      ),
      options: [
        {
          value: 'beginner',
          label: t('landing.quiz.q2.options.beginner', 'Iniciante: Começando agora'),
        },
        {
          value: 'intermediate',
          label: t(
            'landing.quiz.q2.options.intermediate',
            'Intermediário: Já tenho algum conteúdo'
          ),
        },
        {
          value: 'advanced',
          label: t('landing.quiz.q2.options.advanced', 'Avançado: Canal estabelecido'),
        },
        {
          value: 'professional',
          label: t('landing.quiz.q2.options.professional', 'Profissional: Vivo disso'),
        },
      ],
    },
    {
      id: 'tools',
      question: t('landing.quiz.q3.question', 'Você já usa alguma ferramenta de análise?'),
      subtitle: t('landing.quiz.q3.subtitle', 'Isso nos ajuda a entender seu contexto atual'),
      options: [
        {
          value: 'youtube_studio',
          label: t('landing.quiz.q3.options.youtube_studio', 'Apenas YouTube Studio'),
        },
        {
          value: 'other_tools',
          label: t('landing.quiz.q3.options.other_tools', 'Outras ferramentas pagas'),
        },
        {
          value: 'spreadsheets',
          label: t('landing.quiz.q3.options.spreadsheets', 'Planilhas/manual'),
        },
        { value: 'none', label: t('landing.quiz.q3.options.none', 'Nenhuma ferramenta') },
      ],
    },
    {
      id: 'challenge',
      question: t('landing.quiz.q4.question', 'O que mais te atrapalha hoje?'),
      subtitle: t(
        'landing.quiz.q4.subtitle',
        'Identificar o problema é o primeiro passo para resolvê-lo'
      ),
      options: [
        { value: 'growth', label: t('landing.quiz.q4.options.growth', 'Crescimento lento') },
        {
          value: 'monetization',
          label: t('landing.quiz.q4.options.monetization', 'Dificuldade em monetizar'),
        },
        { value: 'content', label: t('landing.quiz.q4.options.content', 'Ideias de conteúdo') },
        {
          value: 'consistency',
          label: t('landing.quiz.q4.options.consistency', 'Manter constância'),
        },
        { value: 'algorithm', label: t('landing.quiz.q4.options.algorithm', 'Entender algoritmo') },
      ],
    },
  ];

  const handleAnswer = (questionId: string, value: string) => {
    setAnswers((prev) => ({ ...prev, [questionId]: value }));
    setCurrentStep((prev) =>
      prev < questions.length - 1 ? prev + 1 : questions.length
    );
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    // Aqui você enviaria os dados para sua API
    console.log('Respostas:', { ...answers, email });
    alert(
      t(
        'landing.quiz.thanks.message',
        'Obrigado! Vamos analisar suas respostas e entrar em contato.'
      )
    );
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
            <h2 className="text-3xl font-bold text-foreground mb-4">
              {t('landing.quiz.thanks.title', 'Obrigado de verdade.')}
            </h2>
            <p className="text-xl text-muted-foreground mb-8">
              {t(
                'landing.quiz.thanks.subtitle',
                'Suas respostas nos ajudam a construir a melhor ferramenta para você.'
              )}
            </p>

            {/* Email Capture */}
            <form onSubmit={handleSubmit} className="max-w-md mx-auto">
              <div className="bg-card rounded-xl p-6 border shadow-lg">
                <h3 className="text-lg font-semibold text-foreground mb-2">
                  {t('landing.quiz.thanks.formTitle', 'Receba sua análise personalizada')}
                </h3>
                <p className="text-sm text-muted-foreground mb-4">
                  {t(
                    'landing.quiz.thanks.formSubtitle',
                    'Deixe seu email e enviaremos insights baseados nas suas respostas'
                  )}
                </p>
                <div className="flex gap-2">
                  <input
                    type="email"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder={t('landing.quiz.thanks.emailPlaceholder', 'seu@email.com')}
                    required
                    className="flex-1 px-4 py-2 border border-input rounded-lg bg-background text-foreground placeholder:text-muted-foreground focus:ring-2 focus:ring-ring focus:border-transparent outline-none"
                  />
                  <button
                    type="submit"
                    className="px-6 py-2 bg-brand text-white font-medium rounded-lg hover:bg-brand/90 transition-colors"
                  >
                    {t('landing.quiz.thanks.submit', 'Enviar')}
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
            {t('landing.quiz.title', 'Seja dono do seu')}
            <span className="text-brand"> {t('landing.quiz.titleHighlight', 'rumo.')}</span>
          </h2>
          <p className="text-xl text-muted-foreground max-w-2xl mx-auto">
            {t(
              'landing.quiz.subtitle',
              'Responda 4 perguntas rápidas e descubra como o TubeQuant pode transformar seu canal'
            )}
          </p>
        </div>

        {/* Progress Bar */}
        <div className="mb-8">
          <div className="flex items-center justify-between text-sm text-muted-foreground mb-2">
            <span>
              {t('landing.quiz.progress', 'Pergunta {{current}} de {{total}}')
                .replace('{{current}}', String(currentStep + 1))
                .replace('{{total}}', String(questions.length))}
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
