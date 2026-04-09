'use client';

import { useState } from 'react';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Textarea } from '@/components/ui/textarea';
import { Label } from '@/components/ui/label';
import { Alert, AlertDescription } from '@/components/ui/alert';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { Badge } from '@/components/ui/badge';
import { Separator } from '@/components/ui/separator';
import { 
  Search, 
  Copy, 
  CheckCircle, 
  XCircle, 
  Loader2, 
  FileText, 
  Hash, 
  Clock,
  Tag,
  Type,
  BookOpen,
  TrendingUp
} from 'lucide-react';
import { cn } from '@/lib/utils';
import { t } from '@/lib/i18n/translate';
import {
  extractSeoElements,
  checkSeoExtractorHealth,
  formatTags,
  formatChapters,
  validateSeoContent,
  prepareSeoContent,
  type SeoExtractionResponse,
  type SeoHealthResponse
} from '@/lib/api/seo-extractor';

interface SeoExtractorProps {
  /** Conteúdo inicial (roteiro ou transcrição) */
  initialContent?: string;
  /** Callback quando SEO é extraído com sucesso */
  onSeoExtracted?: (seoData: SeoExtractionResponse) => void;
  /** Modo compacto para embed em outros componentes */
  compact?: boolean;
}

export function SeoExtractor({ initialContent = '', onSeoExtracted, compact = false }: SeoExtractorProps) {
  const [videoText, setVideoText] = useState(initialContent);
  const [seoData, setSeoData] = useState<SeoExtractionResponse | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [copiedField, setCopiedField] = useState<string | null>(null);
  const [healthStatus, setHealthStatus] = useState<SeoHealthResponse | null>(null);

  const handleExtractSeo = async () => {
    const validation = validateSeoContent(videoText);
    if (!validation.valid) {
      setError(validation.error || 'Contenido inválido');
      return;
    }

    setIsLoading(true);
    setError(null);

    try {
      const preparedContent = prepareSeoContent(videoText);
      const response = await extractSeoElements({ video_text: preparedContent });
      
      if (response.success) {
        setSeoData(response);
        onSeoExtracted?.(response);
      } else {
        setError(response.error || 'Falha na extração SEO');
      }
    } catch (err) {
      console.error('SEO extraction error:', err);
      setError(err instanceof Error ? err.message : 'Erro desconhecido');
    } finally {
      setIsLoading(false);
    }
  };

  const copyToClipboard = async (content: string, fieldName: string) => {
    try {
      await navigator.clipboard.writeText(content);
      setCopiedField(fieldName);
      setTimeout(() => setCopiedField(null), 2000);
    } catch (err) {
      console.error('Failed to copy:', err);
    }
  };

  const checkHealth = async () => {
    try {
      const health = await checkSeoExtractorHealth();
      setHealthStatus(health);
    } catch (err) {
      console.error('Health check failed:', err);
    }
  };

  // Health check on mount
  useState(() => {
    checkHealth();
  });

  if (compact) {
    return (
      <Card className="w-full">
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <TrendingUp className="h-5 w-5" />
            SEO Extractor
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="space-y-2">
            <Label htmlFor="seo-content">Conteúdo do Vídeo</Label>
            <Textarea
              id="seo-content"
              placeholder="Cole seu roteiro ou transcrição aqui..."
              value={videoText}
              onChange={(e) => setVideoText(e.target.value)}
              rows={4}
              className="resize-none"
            />
          </div>
          
          <Button 
            onClick={handleExtractSeo} 
            disabled={isLoading || !videoText.trim()}
            className="w-full"
          >
            {isLoading ? (
              <>
                <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                Extraindo SEO...
              </>
            ) : (
              <>
                <Search className="mr-2 h-4 w-4" />
                Extrair SEO
              </>
            )}
          </Button>

          {error && (
            <Alert variant="destructive">
              <XCircle className="h-4 w-4" />
              <AlertDescription>{error}</AlertDescription>
            </Alert>
          )}

          {seoData?.success && (
            <div className="space-y-3">
              <div className="flex items-center gap-2 text-green-600">
                <CheckCircle className="h-4 w-4" />
                <span className="text-sm font-medium">SEO extraído com sucesso!</span>
              </div>
              
              <div className="grid grid-cols-1 gap-2 text-sm">
                <div>
                  <span className="font-medium">Palavra-chave:</span> {seoData.primary_keyword}
                </div>
                <div>
                  <span className="font-medium">Tags:</span> {seoData.tags}
                </div>
              </div>
            </div>
          )}
        </CardContent>
      </Card>
    );
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-2xl font-bold flex items-center gap-2">
            <TrendingUp className="h-6 w-6" />
            SEO Extractor Plus
          </h2>
          <p className="text-muted-foreground">
            Extraia elementos SEO virais de roteiros e transcrições
          </p>
        </div>
        
        {healthStatus && (
          <Badge 
            variant={healthStatus.status === 'healthy' ? 'default' : 'destructive'}
            className="text-xs"
          >
            {healthStatus.status}
          </Badge>
        )}
      </div>

      {/* Input Section */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <FileText className="h-5 w-5" />
            Conteúdo do Vídeo
          </CardTitle>
          <CardDescription>
            Cole seu roteiro ou transcrição para extração SEO. Mínimo 100 caracteres.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="space-y-2">
            <Label htmlFor="video-text">Conteúdo</Label>
            <Textarea
              id="video-text"
              placeholder="Cole aqui o roteiro completo ou transcrição do vídeo..."
              value={videoText}
              onChange={(e) => setVideoText(e.target.value)}
              rows={8}
              className="resize-none"
            />
            <div className="text-right text-sm text-muted-foreground">
              {videoText.length} / 50.000 caracteres
            </div>
          </div>
          
          <Button 
            onClick={handleExtractSeo} 
            disabled={isLoading || !videoText.trim()}
            size="lg"
            className="w-full"
          >
            {isLoading ? (
              <>
                <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                Extraindo elementos SEO...
              </>
            ) : (
              <>
                <Search className="mr-2 h-4 w-4" />
                Extrair SEO Viral
              </>
            )}
          </Button>

          {error && (
            <Alert variant="destructive">
              <XCircle className="h-4 w-4" />
              <AlertDescription>{error}</AlertDescription>
            </Alert>
          )}
        </CardContent>
      </Card>

      {/* Results Section */}
      {seoData?.success && (
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-green-600">
              <CheckCircle className="h-5 w-5" />
              SEO Extraído com Sucesso
            </CardTitle>
            <CardDescription>
              Elementos SEO virais gerados para: {seoData.primary_keyword}
            </CardDescription>
          </CardHeader>
          <CardContent>
            <Tabs defaultValue="titles" className="w-full">
              <TabsList className="grid w-full grid-cols-5">
                <TabsTrigger value="titles" className="flex items-center gap-1">
                  <Type className="h-4 w-4" />
                  Títulos
                </TabsTrigger>
                <TabsTrigger value="description" className="flex items-center gap-1">
                  <FileText className="h-4 w-4" />
                  Descrição
                </TabsTrigger>
                <TabsTrigger value="tags" className="flex items-center gap-1">
                  <Tag className="h-4 w-4" />
                  Tags
                </TabsTrigger>
                <TabsTrigger value="chapters" className="flex items-center gap-1">
                  <Clock className="h-4 w-4" />
                  Capítulos
                </TabsTrigger>
                <TabsTrigger value="hashtags" className="flex items-center gap-1">
                  <Hash className="h-4 w-4" />
                  Hashtags
                </TabsTrigger>
              </TabsList>

              {/* Viral Titles */}
              <TabsContent value="titles" className="space-y-4">
                <div className="space-y-2">
                  <Label className="text-base font-medium">Títulos Virais</Label>
                  {seoData.viral_titles.map((title, index) => (
                    <div key={index} className="flex items-center gap-2 p-3 bg-muted rounded-lg">
                      <Badge variant="outline" className="text-xs">
                        {index + 1}
                      </Badge>
                      <span className="flex-1">{title}</span>
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={() => copyToClipboard(title, `title-${index}`)}
                      >
                        {copiedField === `title-${index}` ? (
                          <CheckCircle className="h-4 w-4 text-green-600" />
                        ) : (
                          <Copy className="h-4 w-4" />
                        )}
                      </Button>
                    </div>
                  ))}
                </div>
              </TabsContent>

              {/* YouTube Description */}
              <TabsContent value="description" className="space-y-4">
                <div className="space-y-2">
                  <Label className="text-base font-medium">Descrição YouTube (Wealth-Building)</Label>
                  <div className="relative">
                    <Textarea
                      value={seoData.youtube_description}
                      readOnly
                      rows={8}
                      className="resize-none pr-12"
                    />
                    <Button
                      variant="ghost"
                      size="sm"
                      className="absolute top-2 right-2"
                      onClick={() => copyToClipboard(seoData.youtube_description, 'description')}
                    >
                      {copiedField === 'description' ? (
                        <CheckCircle className="h-4 w-4 text-green-600" />
                      ) : (
                        <Copy className="h-4 w-4" />
                      )}
                    </Button>
                  </div>
                </div>
              </TabsContent>

              {/* Tags */}
              <TabsContent value="tags" className="space-y-4">
                <div className="space-y-2">
                  <Label className="text-base font-medium">Tags (15 termos)</Label>
                  <div className="flex flex-wrap gap-2">
                    {formatTags(seoData.tags).map((tag, index) => (
                      <Badge key={index} variant="secondary" className="text-xs">
                        {tag}
                      </Badge>
                    ))}
                  </div>
                  <div className="flex items-center gap-2">
                    <span className="text-sm text-muted-foreground">Formato para YouTube:</span>
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() => copyToClipboard(seoData.tags, 'tags')}
                    >
                      {copiedField === 'tags' ? (
                        <CheckCircle className="h-4 w-4 text-green-600" />
                      ) : (
                        <Copy className="h-4 w-4" />
                      )}
                      Copiar tags
                    </Button>
                  </div>
                </div>
              </TabsContent>

              {/* Chapters */}
              <TabsContent value="chapters" className="space-y-4">
                <div className="space-y-2">
                  <Label className="text-base font-medium">Capítulos com Timestamp</Label>
                  <div className="space-y-2">
                    {formatChapters(seoData.chapters).map((chapter, index) => (
                      <div key={index} className="flex items-center gap-3 p-2 bg-muted rounded">
                        <Badge variant="outline" className="font-mono text-xs">
                          {chapter.time}
                        </Badge>
                        <span className="flex-1 text-sm">{chapter.title}</span>
                      </div>
                    ))}
                  </div>
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => copyToClipboard(seoData.chapters, 'chapters')}
                  >
                    {copiedField === 'chapters' ? (
                      <CheckCircle className="h-4 w-4 text-green-600" />
                    ) : (
                      <Copy className="h-4 w-4" />
                    )}
                    Copiar capítulos
                  </Button>
                </div>
              </TabsContent>

              {/* Hashtags */}
              <TabsContent value="hashtags" className="space-y-4">
                <div className="space-y-2">
                  <Label className="text-base font-medium">Hashtags</Label>
                  <div className="flex flex-wrap gap-2">
                    {seoData.hashtags.map((hashtag, index) => (
                      <Badge key={index} variant="outline" className="text-xs">
                        {hashtag}
                      </Badge>
                    ))}
                  </div>
                  <div className="flex items-center gap-2">
                    <span className="text-sm text-muted-foreground">Formato para redes sociais:</span>
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() => copyToClipboard(seoData.hashtags.join(' '), 'hashtags')}
                    >
                      {copiedField === 'hashtags' ? (
                        <CheckCircle className="h-4 w-4 text-green-600" />
                      ) : (
                        <Copy className="h-4 w-4" />
                      )}
                      Copiar hashtags
                    </Button>
                  </div>
                </div>
              </TabsContent>
            </Tabs>

            <Separator />

            {/* Metadata */}
            <div className="grid grid-cols-2 md:grid-cols-4 gap-4 text-sm">
              <div>
                <span className="font-medium">Palavras:</span>
                <div>{seoData.metadata.word_count}</div>
              </div>
              <div>
                <span className="font-medium">Alvo:</span>
                <div>{seoData.metadata.target_words}</div>
              </div>
              <div>
                <span className="font-medium">Método:</span>
                <div>{seoData.metadata.generation_method}</div>
              </div>
              <div>
                <span className="font-medium">Validação:</span>
                <div className={cn(
                  "font-medium",
                  seoData.metadata.validation.overall_valid ? "text-green-600" : "text-red-600"
                )}>
                  {seoData.metadata.validation.overall_valid ? "✓ Válido" : "✗ Inválido"}
                </div>
              </div>
            </div>
          </CardContent>
        </Card>
      )}
    </div>
  );
}
