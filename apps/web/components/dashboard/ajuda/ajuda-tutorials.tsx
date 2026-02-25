'use client'

import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { BookOpen, ArrowRight, Users, TrendingUp, DollarSign, BarChart3 } from 'lucide-react'
import { useLocale } from '@/lib/contexts/locale-context'
import { t } from '@/lib/i18n/translate'

const TUTORIALS = [
  {
    titleKey: 'ajuda.tutorialFirstSteps',
    descKey: 'ajuda.tutorialFirstStepsDesc',
    icon: Users,
    stepKeys: ['ajuda.step1Login', 'ajuda.step2AddChannels', 'ajuda.step3WaitData', 'ajuda.step4Explore'],
    difficultyKey: 'ajuda.difficultyBeginner',
  },
  {
    titleKey: 'ajuda.tutorialFindOutliers',
    descKey: 'ajuda.tutorialFindOutliersDesc',
    icon: TrendingUp,
    stepKeys: ['ajuda.step1Vph', 'ajuda.step2Identify', 'ajuda.step3Analyze', 'ajuda.step4Apply'],
    difficultyKey: 'ajuda.difficultyBasic',
  },
  {
    titleKey: 'ajuda.tutorialCalcEarnings',
    descKey: 'ajuda.tutorialCalcEarningsDesc',
    icon: DollarSign,
    stepKeys: ['ajuda.step1Access', 'ajuda.step2EnterId', 'ajuda.step3Config', 'ajuda.step4Projections'],
    difficultyKey: 'ajuda.difficultyIntermediate',
  },
  {
    titleKey: 'ajuda.tutorialCompare',
    descKey: 'ajuda.tutorialCompareDesc',
    icon: BarChart3,
    stepKeys: ['ajuda.step1Select', 'ajuda.step2Choose', 'ajuda.step3Metrics', 'ajuda.step4Trends'],
    difficultyKey: 'ajuda.difficultyIntermediate',
  },
] as const

function getDifficultyColor(difficultyKey: string): string {
  if (difficultyKey.includes('Beginner')) return 'bg-green-100 text-green-800 dark:bg-green-900/30 dark:text-green-400'
  if (difficultyKey.includes('Basic')) return 'bg-blue-100 text-blue-800 dark:bg-blue-900/30 dark:text-blue-400'
  if (difficultyKey.includes('Intermediate')) return 'bg-yellow-100 text-yellow-800 dark:bg-yellow-900/30 dark:text-yellow-400'
  return 'bg-gray-100 text-gray-800 dark:bg-gray-800 dark:text-gray-300'
}

export function AjudaTutorials() {
  useLocale()
  return (
    <div data-slot="ajuda-tutorials">
      <h2 className="mb-4 flex items-center gap-2 font-semibold text-foreground">
        <BookOpen className="size-5 text-brand" />
        {t('ajuda.tutorialsTitle', 'Tutoriais Guiados')}
      </h2>
      <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
        {TUTORIALS.map((tutorial, index) => (
          <div
            key={index}
            className="rounded-xl border border-border bg-surface-raised p-5 transition-all duration-300 hover:shadow-lg hover:border-brand/20"
          >
            <div className="flex items-start gap-3">
              <div className="flex size-10 shrink-0 items-center justify-center rounded-lg bg-primary-glow text-brand">
                <tutorial.icon className="size-5" />
              </div>
              <div>
                <h3 className="font-semibold text-foreground">
                  {t(tutorial.titleKey, '')}
                </h3>
                <Badge className={getDifficultyColor(tutorial.difficultyKey)}>
                  {t(tutorial.difficultyKey, '')}
                </Badge>
              </div>
            </div>
            <p className="mt-4 text-foreground-subtle">{t(tutorial.descKey, '')}</p>
            <div className="mt-4 space-y-2">
              <h4 className="text-sm font-semibold text-foreground">{t('ajuda.stepsLabel', 'Passos:')}</h4>
              <ol className="space-y-1">
                {tutorial.stepKeys.map((stepKey, stepIndex) => (
                  <li key={stepIndex} className="flex items-center gap-2 text-sm">
                    <span className="flex size-6 shrink-0 items-center justify-center rounded-full border border-border bg-surface/50 text-xs font-semibold text-brand">
                      {stepIndex + 1}
                    </span>
                    <span className="text-foreground">{t(stepKey, '')}</span>
                  </li>
                ))}
              </ol>
            </div>
            <Button className="mt-4 w-full">
              {t('ajuda.startTutorial', 'Começar Tutorial')}
              <ArrowRight className="ml-2 size-4" />
            </Button>
          </div>
        ))}
      </div>
    </div>
  )
}
