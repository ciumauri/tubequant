"""Repository para favoritos de outliers e keywords (Dia 1 - validação de nicho)."""

from uuid import UUID

from sqlalchemy import select, and_, delete

from app.models.niche import UserLaunchKeywordFavorite, UserLaunchOutlierFavorite, UserLaunchValidationProgress


class OutlierFavoriteRepository:
    def __init__(self, db):
        self.db = db

    def get_favorited_video_ids(self, user_id: str, launch_id: str) -> set[str]:
        """Retorna set de video_ids favoritados pelo usuário para este launch."""
        uid = UUID(user_id) if isinstance(user_id, str) else user_id
        lid = UUID(launch_id) if isinstance(launch_id, str) else launch_id
        stmt = select(UserLaunchOutlierFavorite.video_id).where(
            and_(
                UserLaunchOutlierFavorite.user_id == uid,
                UserLaunchOutlierFavorite.launch_id == lid,
            )
        )
        return {row for row in self.db.scalars(stmt).all()}

    def count_by_launch(self, launch_id: str, user_id: str | None = None) -> int:
        """Conta favoritos únicos (por video_id) para o launch. Opcionalmente filtra por user_id."""
        lid = UUID(launch_id) if isinstance(launch_id, str) else launch_id
        stmt = select(UserLaunchOutlierFavorite.video_id).where(
            UserLaunchOutlierFavorite.launch_id == lid
        )
        if user_id:
            uid = UUID(user_id) if isinstance(user_id, str) else user_id
            stmt = stmt.where(UserLaunchOutlierFavorite.user_id == uid)
        stmt = stmt.distinct()
        return len(set(self.db.scalars(stmt).all()))

    def list_by_launch(self, user_id: str, launch_id: str) -> list[UserLaunchOutlierFavorite]:
        """Lista todos os favoritos do usuário para o launch, ordenados do mais recente."""
        uid = UUID(user_id) if isinstance(user_id, str) else user_id
        lid = UUID(launch_id) if isinstance(launch_id, str) else launch_id
        stmt = select(UserLaunchOutlierFavorite).where(
            and_(
                UserLaunchOutlierFavorite.user_id == uid,
                UserLaunchOutlierFavorite.launch_id == lid,
            )
        ).order_by(UserLaunchOutlierFavorite.created_at.desc())
        return list(self.db.scalars(stmt).all())

    def add(
        self,
        user_id: str,
        launch_id: str,
        video_id: str,
        title: str | None = None,
        title_translated: str | None = None,
        thumbnail_url: str | None = None,
        channel_title: str | None = None,
        view_count_text: str | None = None,
        published_time_text: str | None = None,
    ) -> bool:
        """Adiciona favorito com metadados opcionais. Retorna True se adicionou, False se já existia."""
        uid = UUID(user_id) if isinstance(user_id, str) else user_id
        lid = UUID(launch_id) if isinstance(launch_id, str) else launch_id
        existing = self.db.scalar(
            select(UserLaunchOutlierFavorite).where(
                and_(
                    UserLaunchOutlierFavorite.user_id == uid,
                    UserLaunchOutlierFavorite.launch_id == lid,
                    UserLaunchOutlierFavorite.video_id == video_id,
                )
            )
        )
        if existing:
            return False
        self.db.add(UserLaunchOutlierFavorite(
            user_id=uid, launch_id=lid, video_id=video_id,
            title=title, title_translated=title_translated,
            thumbnail_url=thumbnail_url,
            channel_title=channel_title, view_count_text=view_count_text,
            published_time_text=published_time_text,
        ))
        self.db.commit()
        return True

    def remove(self, user_id: str, launch_id: str, video_id: str) -> bool:
        """Remove favorito. Retorna True se removeu."""
        uid = UUID(user_id) if isinstance(user_id, str) else user_id
        lid = UUID(launch_id) if isinstance(launch_id, str) else launch_id
        row = self.db.scalar(
            select(UserLaunchOutlierFavorite).where(
                and_(
                    UserLaunchOutlierFavorite.user_id == uid,
                    UserLaunchOutlierFavorite.launch_id == lid,
                    UserLaunchOutlierFavorite.video_id == video_id,
                )
            )
        )
        if not row:
            return False
        self.db.delete(row)
        self.db.commit()
        return True

    def toggle(
        self,
        user_id: str,
        launch_id: str,
        video_id: str,
        title: str | None = None,
        title_translated: str | None = None,
        thumbnail_url: str | None = None,
        channel_title: str | None = None,
        view_count_text: str | None = None,
        published_time_text: str | None = None,
    ) -> bool:
        """Alterna favorito. Retorna True se está favoritado após o toggle."""
        if self.remove(user_id, launch_id, video_id):
            return False
        self.add(
            user_id, launch_id, video_id,
            title=title, title_translated=title_translated,
            thumbnail_url=thumbnail_url,
            channel_title=channel_title, view_count_text=view_count_text,
            published_time_text=published_time_text,
        )
        return True

    def delete_all_by_launch_id(self, launch_id: str) -> None:
        """Remove todos os favoritos do launch."""
        lid = UUID(launch_id) if isinstance(launch_id, str) else launch_id
        stmt = delete(UserLaunchOutlierFavorite).where(UserLaunchOutlierFavorite.launch_id == lid)
        self.db.execute(stmt)
        self.db.commit()


class KeywordFavoriteRepository:
    def __init__(self, db):
        self.db = db

    def get_favorited_keywords(self, user_id: str, launch_id: str) -> list[UserLaunchKeywordFavorite]:
        uid = UUID(user_id) if isinstance(user_id, str) else user_id
        lid = UUID(launch_id) if isinstance(launch_id, str) else launch_id
        stmt = select(UserLaunchKeywordFavorite).where(
            and_(
                UserLaunchKeywordFavorite.user_id == uid,
                UserLaunchKeywordFavorite.launch_id == lid,
            )
        ).order_by(UserLaunchKeywordFavorite.created_at.desc())
        return list(self.db.scalars(stmt).all())

    def get_favorited_keyword_texts(self, user_id: str, launch_id: str) -> set[str]:
        return {r.keyword for r in self.get_favorited_keywords(user_id, launch_id)}

    def count_by_launch(self, launch_id: str, user_id: str | None = None) -> int:
        lid = UUID(launch_id) if isinstance(launch_id, str) else launch_id
        stmt = select(UserLaunchKeywordFavorite.keyword).where(
            UserLaunchKeywordFavorite.launch_id == lid
        )
        if user_id:
            uid = UUID(user_id) if isinstance(user_id, str) else user_id
            stmt = stmt.where(UserLaunchKeywordFavorite.user_id == uid)
        return len(self.db.scalars(stmt).all())

    def toggle(
        self,
        user_id: str,
        launch_id: str,
        keyword: str,
        volume_score: int | None = None,
        trend: str | None = None,
        frequency: int | None = None,
        trends_score: int | None = None,
    ) -> bool:
        """Alterna favorito. Retorna True se está favoritado após o toggle."""
        uid = UUID(user_id) if isinstance(user_id, str) else user_id
        lid = UUID(launch_id) if isinstance(launch_id, str) else launch_id
        existing = self.db.scalar(
            select(UserLaunchKeywordFavorite).where(
                and_(
                    UserLaunchKeywordFavorite.user_id == uid,
                    UserLaunchKeywordFavorite.launch_id == lid,
                    UserLaunchKeywordFavorite.keyword == keyword,
                )
            )
        )
        if existing:
            self.db.delete(existing)
            self.db.commit()
            return False
        self.db.add(UserLaunchKeywordFavorite(
            user_id=uid,
            launch_id=lid,
            keyword=keyword,
            volume_score=volume_score,
            trend=trend,
            frequency=frequency,
            trends_score=trends_score,
        ))
        self.db.commit()
        return True

    def delete_all_by_launch_id(self, launch_id: str) -> None:
        lid = UUID(launch_id) if isinstance(launch_id, str) else launch_id
        self.db.execute(delete(UserLaunchKeywordFavorite).where(UserLaunchKeywordFavorite.launch_id == lid))
        self.db.commit()


class ValidationProgressRepository:
    def __init__(self, db):
        self.db = db

    def get_or_create(self, launch_id: str) -> UserLaunchValidationProgress:
        from uuid import UUID
        lid = UUID(launch_id) if isinstance(launch_id, str) else launch_id
        row = self.db.scalar(select(UserLaunchValidationProgress).where(
            UserLaunchValidationProgress.launch_id == lid
        ))
        if row:
            return row
        row = UserLaunchValidationProgress(launch_id=lid)
        self.db.add(row)
        self.db.commit()
        self.db.refresh(row)
        return row

    def mark_alert_viewed(self, launch_id: str) -> None:
        row = self.get_or_create(launch_id)
        row.alert_viewed = True
        self.db.commit()

    def increment_searches(self, launch_id: str) -> int:
        row = self.get_or_create(launch_id)
        row.searches_count += 1
        self.db.commit()
        self.db.refresh(row)
        return row.searches_count

    def delete_by_launch_id(self, launch_id: str) -> bool:
        """Remove o progresso de validação do launch (reset). Retorna True se removeu."""
        from uuid import UUID
        lid = UUID(launch_id) if isinstance(launch_id, str) else launch_id
        row = self.db.scalar(select(UserLaunchValidationProgress).where(
            UserLaunchValidationProgress.launch_id == lid
        ))
        if row:
            self.db.delete(row)
            self.db.commit()
            return True
        return False
