'use client';

import { useState } from 'react';
import { Search, TrendingUp, Globe, BarChart3, Users, Eye, Clock } from 'lucide-react';
import { cn } from '@/lib/utils';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';

interface ChannelResult {
  channel_id: string;
  title: string;
  description: string;
  thumbnail_url: string;
  subscriber_count: number;
  video_count: number;
  total_views: number;
  avg_views_per_video: number;
  engagement_rate: number;
  country: string;
  recommendation_score?: number;
}

interface NicheCategory {
  id: string;
  name: string;
  description: string;
}

export function ChannelDiscovery() {
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedNiche, setSelectedNiche] = useState('');
  const [minSubscribers, setMinSubscribers] = useState(10000);
  const [maxSubscribers, setMaxSubscribers] = useState('');
  const [results, setResults] = useState<ChannelResult[]>([]);
  const [loading, setLoading] = useState(false);
  const [activeTab, setActiveTab] = useState<'search' | 'trending' | 'niches'>('search');

  const niches: NicheCategory[] = [
    { id: '20', name: 'Gaming', description: 'Jogos e e-sports' },
    { id: '10', name: 'Música', description: 'Músicas e covers' },
    { id: '22', name: 'Blogs', description: 'Vlogs e vida cotidiana' },
    { id: '23', name: 'Comédia', description: 'Humor e entretenimento' },
    { id: '26', name: 'Como Fazer', description: 'Tutoriais e DIY' },
    { id: '27', name: 'Educação', description: 'Cursos e aprendizado' },
    { id: '28', name: 'Tecnologia', description: 'Tech e reviews' },
    { id: '17', name: 'Esportes', description: 'Esportes e fitness' },
  ];

  const handleSearch = async () => {
    if (!searchQuery.trim()) return;
    
    setLoading(true);
    try {
      const params = new URLSearchParams({
        q: searchQuery,
        min_subscribers: minSubscribers.toString(),
        country: 'BR',
        max_results: '50',
      });
      
      if (maxSubscribers) {
        params.append('max_subscribers', maxSubscribers);
      }
      
      const response = await fetch(`/api/discovery/search?${params}`, {
        headers: {
          'Authorization': `Bearer ${localStorage.getItem('token')}`,
        },
      });
      
      if (response.ok) {
        const data = await response.json();
        setResults(data);
      }
    } catch (error) {
      console.error('Erro na busca:', error);
    } finally {
      setLoading(false);
    }
  };

  const handleGetRecommendations = async (niche: string) => {
    setLoading(true);
    try {
      const params = new URLSearchParams({
        niche,
        min_subscribers: minSubscribers.toString(),
        country: 'BR',
      });
      
      if (maxSubscribers) {
        params.append('max_subscribers', maxSubscribers);
      }
      
      const response = await fetch(`/api/discovery/recommendations?${params}`, {
        headers: {
          'Authorization': `Bearer ${localStorage.getItem('token')}`,
        },
      });
      
      if (response.ok) {
        const data = await response.json();
        setResults(data);
      }
    } catch (error) {
      console.error('Erro nas recomendações:', error);
    } finally {
      setLoading(false);
    }
  };

  const formatNumber = (num: number) => {
    if (num >= 1000000) return `${(num / 1000000).toFixed(1)}M`;
    if (num >= 1000) return `${(num / 1000).toFixed(1)}K`;
    return num.toString();
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-foreground">Descoberta de Canais</h1>
        <p className="text-foreground-subtle">
          Encontre canais performáticos globais e analise nichos promissores
        </p>
      </div>

      {/* Tabs */}
      <div className="flex gap-2 border-b border-border">
        <button
          onClick={() => setActiveTab('search')}
          className={cn(
            'px-4 py-2 text-sm font-medium transition-colors',
            activeTab === 'search'
              ? 'text-brand border-b-2 border-brand'
              : 'text-foreground-subtle hover:text-foreground'
          )}
        >
          <Search className="mr-2 inline h-4 w-4" />
          Buscar Canais
        </button>
        <button
          onClick={() => setActiveTab('trending')}
          className={cn(
            'px-4 py-2 text-sm font-medium transition-colors',
            activeTab === 'trending'
              ? 'text-brand border-b-2 border-brand'
              : 'text-foreground-subtle hover:text-foreground'
          )}
        >
          <TrendingUp className="mr-2 inline h-4 w-4" />
          Em Alta
        </button>
        <button
          onClick={() => setActiveTab('niches')}
          className={cn(
            'px-4 py-2 text-sm font-medium transition-colors',
            activeTab === 'niches'
              ? 'text-brand border-b-2 border-brand'
              : 'text-foreground-subtle hover:text-foreground'
          )}
        >
          <Globe className="mr-2 inline h-4 w-4" />
          Nichos
        </button>
      </div>

      {/* Filters */}
      <div className="rounded-xl border border-border bg-surface p-6">
        <div className="grid gap-4 md:grid-cols-4">
          {activeTab === 'search' && (
            <div className="md:col-span-2">
              <label className="mb-2 block text-sm font-medium text-foreground">
                Palavra-chave
              </label>
              <div className="flex gap-2">
                <Input
                  placeholder="Ex: tecnologia, gaming, culinária..."
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  className="flex-1"
                />
                <Button onClick={handleSearch} disabled={loading}>
                  <Search className="h-4 w-4" />
                </Button>
              </div>
            </div>
          )}

          <div>
            <label className="mb-2 block text-sm font-medium text-foreground">
              Mínimo de Inscritos
            </label>
            <Input
              type="number"
              value={minSubscribers}
              onChange={(e) => setMinSubscribers(Number(e.target.value))}
              placeholder="10.000"
            />
          </div>

          <div>
            <label className="mb-2 block text-sm font-medium text-foreground">
              Máximo de Inscritos
            </label>
            <Input
              type="number"
              value={maxSubscribers}
              onChange={(e) => setMaxSubscribers(e.target.value)}
              placeholder="Opcional"
            />
          </div>
        </div>
      </div>

      {/* Nichos Grid */}
      {activeTab === 'niches' && (
        <div className="grid gap-4 md:grid-cols-3 lg:grid-cols-4">
          {niches.map((niche) => (
            <button
              key={niche.id}
              onClick={() => handleGetRecommendations(niche.name)}
              className="rounded-lg border border-border bg-surface p-4 text-left transition-all hover:border-brand hover:bg-accent"
            >
              <h3 className="font-semibold text-foreground">{niche.name}</h3>
              <p className="text-sm text-foreground-subtle">{niche.description}</p>
            </button>
          ))}
        </div>
      )}

      {/* Results */}
      {results.length > 0 && (
        <div className="space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-lg font-semibold text-foreground">
              {results.length} canais encontrados
            </h2>
            <div className="text-sm text-foreground-subtle">
              Ordenado por relevância
            </div>
          </div>

          <div className="space-y-4">
            {results.map((channel) => (
              <div
                key={channel.channel_id}
                className="rounded-xl border border-border bg-surface p-6 transition-all hover:border-brand hover:shadow-lg"
              >
                <div className="flex gap-4">
                  <img
                    src={channel.thumbnail_url}
                    alt={channel.title}
                    className="h-16 w-16 rounded-lg object-cover"
                  />
                  <div className="flex-1">
                    <div className="flex items-start justify-between">
                      <div>
                        <h3 className="font-semibold text-foreground">{channel.title}</h3>
                        <p className="mt-1 text-sm text-foreground-subtle line-clamp-2">
                          {channel.description}
                        </p>
                      </div>
                      {channel.recommendation_score && (
                        <div className="ml-4 rounded-lg bg-brand px-3 py-1 text-sm font-semibold text-brand-foreground">
                          {channel.recommendation_score}%
                        </div>
                      )}
                    </div>

                    <div className="mt-4 grid grid-cols-2 gap-4 md:grid-cols-5">
                      <div className="flex items-center gap-2">
                        <Users className="h-4 w-4 text-foreground-subtle" />
                        <div>
                          <div className="text-xs text-foreground-subtle">Inscritos</div>
                          <div className="text-sm font-medium text-foreground">
                            {formatNumber(channel.subscriber_count)}
                          </div>
                        </div>
                      </div>
                      <div className="flex items-center gap-2">
                        <Eye className="h-4 w-4 text-foreground-subtle" />
                        <div>
                          <div className="text-xs text-foreground-subtle">Views/vídeo</div>
                          <div className="text-sm font-medium text-foreground">
                            {formatNumber(channel.avg_views_per_video)}
                          </div>
                        </div>
                      </div>
                      <div className="flex items-center gap-2">
                        <BarChart3 className="h-4 w-4 text-foreground-subtle" />
                        <div>
                          <div className="text-xs text-foreground-subtle">Vídeos</div>
                          <div className="text-sm font-medium text-foreground">
                            {channel.video_count}
                          </div>
                        </div>
                      </div>
                      <div className="flex items-center gap-2">
                        <TrendingUp className="h-4 w-4 text-foreground-subtle" />
                        <div>
                          <div className="text-xs text-foreground-subtle">Engajamento</div>
                          <div className="text-sm font-medium text-foreground">
                            {channel.engagement_rate.toFixed(1)}%
                          </div>
                        </div>
                      </div>
                      <div className="flex items-center gap-2">
                        <Globe className="h-4 w-4 text-foreground-subtle" />
                        <div>
                          <div className="text-xs text-foreground-subtle">País</div>
                          <div className="text-sm font-medium text-foreground">
                            {channel.country}
                          </div>
                        </div>
                      </div>
                    </div>

                    <div className="mt-4 flex gap-2">
                      <Button size="sm" variant="outline">
                        Analisar Canal
                      </Button>
                      <Button size="sm">
                        Adicionar ao Rastreamento
                      </Button>
                    </div>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {loading && (
        <div className="flex items-center justify-center py-12">
          <div className="text-center">
            <div className="mx-auto h-8 w-8 animate-spin rounded-full border-4 border-brand border-t-transparent"></div>
            <p className="mt-4 text-foreground-subtle">Buscando canais...</p>
          </div>
        </div>
      )}
    </div>
  );
}
