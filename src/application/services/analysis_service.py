import io
import logging
import warnings
from datetime import datetime, timedelta
from typing import Optional
from collections import defaultdict

import matplotlib
matplotlib.use('Agg')  # Non-interactive backend
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import numpy as np
import pandas as pd
import seaborn as sns

from src.domain.entities import Match, MatchResult
from src.domain.repositories import MatchRepository

logger = logging.getLogger(__name__)

# Set style for all plots
plt.style.use('dark_background')
sns.set_theme(style="darkgrid", palette="bright")


class AnalysisService:
    """Service for generating statistical analysis and charts."""

    COLORS = {
        'win': '#00ff88',
        'loss': '#ff4444',
        'draw': '#ffaa00',
        'primary': '#00d4ff',
        'secondary': '#ff6b6b',
        'accent': '#ffd93d',
        'bg': '#1a1a2e',
        'grid': '#333355',
    }

    def __init__(self, repository: MatchRepository):
        self._repository = repository

    async def generate_win_rate_chart(
        self,
        player_tag: str,
        days: int = 30,
    ) -> Optional[io.BytesIO]:
        """Generate win rate over time chart."""
        since = datetime.now() - timedelta(days=days)
        matches = await self._repository.get_matches_since(since, player_tag)

        if len(matches) < 2:
            return None

        # Calculate cumulative win rate
        df = self._matches_to_dataframe(matches, player_tag)
        df = df.sort_values('timestamp')

        df['cumulative_wins'] = (df['result'] == 'win').cumsum()
        df['cumulative_games'] = range(1, len(df) + 1)
        df['cumulative_win_rate'] = df['cumulative_wins'] / df['cumulative_games'] * 100

        # Calculate rolling win rate (last 10 games)
        df['rolling_win'] = (df['result'] == 'win').rolling(window=10, min_periods=1).mean() * 100

        # Create figure
        fig, ax = plt.subplots(figsize=(12, 6), facecolor=self.COLORS['bg'])
        ax.set_facecolor(self.COLORS['bg'])

        # Plot cumulative win rate
        ax.plot(
            df['timestamp'], df['cumulative_win_rate'],
            color=self.COLORS['primary'], linewidth=2.5,
            label='Cumulative Win Rate', marker='o', markersize=4
        )

        # Plot rolling win rate
        ax.plot(
            df['timestamp'], df['rolling_win'],
            color=self.COLORS['accent'], linewidth=2, linestyle='--',
            label='Rolling Win Rate (10 games)', alpha=0.8
        )

        # Add 50% reference line
        ax.axhline(y=50, color=self.COLORS['loss'], linestyle=':', alpha=0.5, label='50% Baseline')

        # Formatting
        ax.set_xlabel('Date', fontsize=12, color='white')
        ax.set_ylabel('Win Rate (%)', fontsize=12, color='white')
        ax.set_title(
            f'Win Rate Analysis - Last {days} Days\n({len(matches)} matches)',
            fontsize=14, fontweight='bold', color='white', pad=20
        )

        ax.xaxis.set_major_formatter(mdates.DateFormatter('%m/%d'))
        ax.xaxis.set_major_locator(mdates.DayLocator(interval=max(1, days // 10)))
        plt.xticks(rotation=45)

        ax.set_ylim(0, 100)
        ax.legend(loc='upper left', facecolor=self.COLORS['bg'], edgecolor='white')
        ax.grid(True, alpha=0.3, color=self.COLORS['grid'])

        # Add stats annotation
        final_wr = df['cumulative_win_rate'].iloc[-1]
        ax.annotate(
            f'Current: {final_wr:.1f}%',
            xy=(df['timestamp'].iloc[-1], final_wr),
            xytext=(10, 10), textcoords='offset points',
            fontsize=10, color=self.COLORS['win'] if final_wr >= 50 else self.COLORS['loss'],
            fontweight='bold'
        )

        plt.tight_layout()
        return self._fig_to_bytes(fig)

    async def generate_match_type_chart(
        self,
        player_tag: str,
    ) -> Optional[io.BytesIO]:
        """Generate performance by match type bar chart."""
        stats = await self._repository.get_stats(player_tag)
        by_type = stats.get('by_type', {})

        if not by_type:
            return None

        # Prepare data
        types = list(by_type.keys())
        wins = [by_type[t]['wins'] for t in types]
        losses = [by_type[t]['losses'] for t in types]
        win_rates = [by_type[t]['win_rate'] for t in types]

        x = np.arange(len(types))
        width = 0.35

        # Create figure with two subplots
        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 6), facecolor=self.COLORS['bg'])

        for ax in [ax1, ax2]:
            ax.set_facecolor(self.COLORS['bg'])

        # Left plot: Stacked bar chart
        bars1 = ax1.bar(x, wins, width, label='Wins', color=self.COLORS['win'], edgecolor='white', linewidth=0.5)
        bars2 = ax1.bar(x, losses, width, bottom=wins, label='Losses', color=self.COLORS['loss'], edgecolor='white', linewidth=0.5)

        ax1.set_xlabel('Match Type', fontsize=12, color='white')
        ax1.set_ylabel('Number of Matches', fontsize=12, color='white')
        ax1.set_title('Win/Loss Distribution by Type', fontsize=14, fontweight='bold', color='white')
        ax1.set_xticks(x)
        ax1.set_xticklabels(types, rotation=45, ha='right')
        ax1.legend(facecolor=self.COLORS['bg'], edgecolor='white')
        ax1.grid(True, alpha=0.3, axis='y', color=self.COLORS['grid'])

        # Add value labels
        for bar, win, loss in zip(bars1, wins, losses):
            height = win + loss
            ax1.annotate(
                f'{height}',
                xy=(bar.get_x() + bar.get_width() / 2, height),
                xytext=(0, 3), textcoords='offset points',
                ha='center', va='bottom', fontsize=9, color='white'
            )

        # Right plot: Win rate horizontal bar
        colors = [self.COLORS['win'] if wr >= 50 else self.COLORS['loss'] for wr in win_rates]
        bars3 = ax2.barh(types, win_rates, color=colors, edgecolor='white', linewidth=0.5)

        ax2.axvline(x=50, color='white', linestyle='--', alpha=0.5, label='50% Baseline')
        ax2.set_xlabel('Win Rate (%)', fontsize=12, color='white')
        ax2.set_title('Win Rate by Match Type', fontsize=14, fontweight='bold', color='white')
        ax2.set_xlim(0, 100)
        ax2.grid(True, alpha=0.3, axis='x', color=self.COLORS['grid'])

        # Add percentage labels
        for bar, wr in zip(bars3, win_rates):
            ax2.annotate(
                f'{wr:.1f}%',
                xy=(wr, bar.get_y() + bar.get_height() / 2),
                xytext=(5, 0), textcoords='offset points',
                ha='left', va='center', fontsize=10, color='white', fontweight='bold'
            )

        plt.tight_layout()
        return self._fig_to_bytes(fig)

    async def generate_hourly_heatmap(
        self,
        player_tag: str,
        days: int = 30,
    ) -> Optional[io.BytesIO]:
        """Generate hourly activity and performance heatmap."""
        since = datetime.now() - timedelta(days=days)
        matches = await self._repository.get_matches_since(since, player_tag)

        if len(matches) < 5:
            return None

        df = self._matches_to_dataframe(matches, player_tag)

        # Create hour and day of week columns
        df['hour'] = df['timestamp'].dt.hour
        df['day_of_week'] = df['timestamp'].dt.dayofweek
        df['is_win'] = (df['result'] == 'win').astype(int)

        # Create pivot tables
        activity = df.pivot_table(
            index='day_of_week', columns='hour',
            values='is_win', aggfunc='count', fill_value=0
        )

        win_rate = df.pivot_table(
            index='day_of_week', columns='hour',
            values='is_win', aggfunc='mean', fill_value=0
        ) * 100

        # Create figure
        fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(14, 10), facecolor=self.COLORS['bg'])

        days = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']

        # Activity heatmap
        sns.heatmap(
            activity, ax=ax1, cmap='YlOrRd', annot=True, fmt='g',
            cbar_kws={'label': 'Games Played'},
            xticklabels=[f'{h:02d}' for h in range(24)],
            yticklabels=days[:len(activity)]
        )
        ax1.set_title('Activity Heatmap (Games per Hour/Day)', fontsize=14, fontweight='bold', color='white', pad=10)
        ax1.set_xlabel('Hour of Day', fontsize=12, color='white')
        ax1.set_ylabel('Day of Week', fontsize=12, color='white')

        # Win rate heatmap
        sns.heatmap(
            win_rate, ax=ax2, cmap='RdYlGn', annot=True, fmt='.0f',
            center=50, vmin=0, vmax=100,
            cbar_kws={'label': 'Win Rate (%)'},
            xticklabels=[f'{h:02d}' for h in range(24)],
            yticklabels=days[:len(win_rate)]
        )
        ax2.set_title('Win Rate Heatmap by Hour/Day', fontsize=14, fontweight='bold', color='white', pad=10)
        ax2.set_xlabel('Hour of Day', fontsize=12, color='white')
        ax2.set_ylabel('Day of Week', fontsize=12, color='white')

        plt.tight_layout()
        return self._fig_to_bytes(fig)

    async def generate_performance_summary(
        self,
        player_tag: str,
    ) -> Optional[io.BytesIO]:
        """Generate comprehensive performance summary dashboard."""
        matches = await self._repository.get_all(player_tag, limit=500)

        if len(matches) < 5:
            return None

        df = self._matches_to_dataframe(matches, player_tag)
        stats = await self._repository.get_stats(player_tag)

        # Create figure with multiple subplots
        fig = plt.figure(figsize=(16, 12), facecolor=self.COLORS['bg'])

        # Define grid
        gs = fig.add_gridspec(3, 3, hspace=0.3, wspace=0.3)

        # 1. Win/Loss Pie Chart
        ax1 = fig.add_subplot(gs[0, 0])
        ax1.set_facecolor(self.COLORS['bg'])

        sizes = [stats['wins'], stats['losses'], stats['draws']]
        labels = ['Wins', 'Losses', 'Draws']
        colors = [self.COLORS['win'], self.COLORS['loss'], self.COLORS['draw']]
        explode = (0.05, 0.05, 0.05)

        wedges, texts, autotexts = ax1.pie(
            sizes, explode=explode, labels=labels, colors=colors,
            autopct='%1.1f%%', shadow=True, startangle=90,
            textprops={'color': 'white', 'fontweight': 'bold'}
        )
        ax1.set_title('Overall Results', fontsize=12, fontweight='bold', color='white')

        # 2. Crown Distribution Histogram
        ax2 = fig.add_subplot(gs[0, 1])
        ax2.set_facecolor(self.COLORS['bg'])

        if 'crowns' in df.columns:
            crowns_data = df['crowns'].dropna()
            ax2.hist(crowns_data, bins=range(0, 5), color=self.COLORS['primary'],
                    edgecolor='white', alpha=0.8, align='left')
            ax2.set_xlabel('Crowns', color='white')
            ax2.set_ylabel('Frequency', color='white')
            ax2.set_title('Crown Distribution', fontsize=12, fontweight='bold', color='white')
            ax2.set_xticks(range(0, 4))
            ax2.grid(True, alpha=0.3, color=self.COLORS['grid'])

        # 3. Win Rate Gauge
        ax3 = fig.add_subplot(gs[0, 2])
        ax3.set_facecolor(self.COLORS['bg'])

        win_rate = stats['win_rate']
        self._draw_gauge(ax3, win_rate, 'Win Rate')

        # 4. Performance Trend (bottom spanning)
        ax4 = fig.add_subplot(gs[1, :])
        ax4.set_facecolor(self.COLORS['bg'])

        df_sorted = df.sort_values('timestamp')
        df_sorted['cumulative_wr'] = (df_sorted['result'] == 'win').expanding().mean() * 100
        df_sorted['rolling_wr'] = (df_sorted['result'] == 'win').rolling(20, min_periods=1).mean() * 100

        ax4.fill_between(
            range(len(df_sorted)), 50, df_sorted['rolling_wr'],
            where=(df_sorted['rolling_wr'] >= 50),
            color=self.COLORS['win'], alpha=0.3, label='Above 50%'
        )
        ax4.fill_between(
            range(len(df_sorted)), 50, df_sorted['rolling_wr'],
            where=(df_sorted['rolling_wr'] < 50),
            color=self.COLORS['loss'], alpha=0.3, label='Below 50%'
        )
        ax4.plot(range(len(df_sorted)), df_sorted['rolling_wr'],
                color=self.COLORS['primary'], linewidth=2, label='Rolling WR (20 games)')
        ax4.axhline(y=50, color='white', linestyle='--', alpha=0.5)

        ax4.set_xlabel('Match Number', color='white')
        ax4.set_ylabel('Win Rate (%)', color='white')
        ax4.set_title('Performance Trend Over Time', fontsize=12, fontweight='bold', color='white')
        ax4.legend(loc='upper left', facecolor=self.COLORS['bg'], edgecolor='white')
        ax4.grid(True, alpha=0.3, color=self.COLORS['grid'])
        ax4.set_ylim(0, 100)

        # 5. Stats text box
        ax5 = fig.add_subplot(gs[2, :])
        ax5.set_facecolor(self.COLORS['bg'])
        ax5.axis('off')

        stats_text = (
            f"{'=' * 60}\n"
            f"STATISTICAL SUMMARY\n"
            f"{'=' * 60}\n\n"
            f"Total Matches Analyzed: {stats['total']:,}\n"
            f"Wins: {stats['wins']:,} | Losses: {stats['losses']:,} | Draws: {stats['draws']:,}\n"
            f"Win Rate: {stats['win_rate']:.2f}%\n\n"
            f"Standard Deviation: {df['is_win'].std() * 100:.2f}%\n"
            f"Confidence Interval (95%): {self._confidence_interval(df['is_win'])}\n"
        )

        ax5.text(
            0.5, 0.5, stats_text,
            transform=ax5.transAxes, fontsize=11,
            verticalalignment='center', horizontalalignment='center',
            fontfamily='monospace', color='white',
            bbox=dict(boxstyle='round', facecolor=self.COLORS['bg'], edgecolor=self.COLORS['primary'])
        )

        # Main title
        fig.suptitle(
            f'Performance Analytics Dashboard\nPlayer: #{player_tag}',
            fontsize=16, fontweight='bold', color='white', y=0.98
        )

        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            plt.tight_layout(rect=[0, 0, 1, 0.95])
        return self._fig_to_bytes(fig)

    async def generate_streak_analysis(
        self,
        player_tag: str,
    ) -> Optional[io.BytesIO]:
        """Generate win/loss streak analysis."""
        matches = await self._repository.get_all(player_tag, limit=200)

        if len(matches) < 10:
            return None

        df = self._matches_to_dataframe(matches, player_tag)
        df = df.sort_values('timestamp')

        # Calculate streaks
        df['is_win'] = (df['result'] == 'win').astype(int)
        df['streak_group'] = (df['is_win'] != df['is_win'].shift()).cumsum()

        streaks = df.groupby('streak_group').agg({
            'is_win': 'first',
            'timestamp': 'count'
        }).rename(columns={'timestamp': 'length'})

        win_streaks = streaks[streaks['is_win'] == 1]['length']
        loss_streaks = streaks[streaks['is_win'] == 0]['length']

        # Create figure
        fig, axes = plt.subplots(2, 2, figsize=(14, 10), facecolor=self.COLORS['bg'])

        for ax in axes.flat:
            ax.set_facecolor(self.COLORS['bg'])

        # 1. Win streak distribution
        ax1 = axes[0, 0]
        if len(win_streaks) > 0:
            ax1.hist(win_streaks, bins=range(1, int(win_streaks.max()) + 2),
                    color=self.COLORS['win'], edgecolor='white', alpha=0.8, align='left')
        ax1.set_xlabel('Streak Length', color='white')
        ax1.set_ylabel('Frequency', color='white')
        ax1.set_title(f'Win Streak Distribution\nMax: {win_streaks.max() if len(win_streaks) > 0 else 0}',
                     fontsize=12, fontweight='bold', color='white')
        ax1.grid(True, alpha=0.3, color=self.COLORS['grid'])

        # 2. Loss streak distribution
        ax2 = axes[0, 1]
        if len(loss_streaks) > 0:
            ax2.hist(loss_streaks, bins=range(1, int(loss_streaks.max()) + 2),
                    color=self.COLORS['loss'], edgecolor='white', alpha=0.8, align='left')
        ax2.set_xlabel('Streak Length', color='white')
        ax2.set_ylabel('Frequency', color='white')
        ax2.set_title(f'Loss Streak Distribution\nMax: {loss_streaks.max() if len(loss_streaks) > 0 else 0}',
                     fontsize=12, fontweight='bold', color='white')
        ax2.grid(True, alpha=0.3, color=self.COLORS['grid'])

        # 3. Streak timeline
        ax3 = axes[1, :]
        ax3 = fig.add_subplot(2, 1, 2)
        ax3.set_facecolor(self.COLORS['bg'])

        # Create streak visualization
        colors = [self.COLORS['win'] if w == 1 else self.COLORS['loss'] for w in df['is_win']]
        ax3.bar(range(len(df)), df['is_win'] * 2 - 1, color=colors, width=1.0, edgecolor='none')

        ax3.axhline(y=0, color='white', linestyle='-', alpha=0.5)
        ax3.set_xlabel('Match Number', color='white')
        ax3.set_ylabel('Result', color='white')
        ax3.set_yticks([-1, 1])
        ax3.set_yticklabels(['Loss', 'Win'])
        ax3.set_title('Match Results Timeline', fontsize=12, fontweight='bold', color='white')
        ax3.set_xlim(0, len(df))

        plt.tight_layout()
        return self._fig_to_bytes(fig)

    def _matches_to_dataframe(self, matches: list[Match], player_tag: str) -> pd.DataFrame:
        """Convert matches to pandas DataFrame."""
        data = []
        tag = player_tag.upper().lstrip('#')

        for match in matches:
            result = match.get_result_for_player(player_tag)
            player = match.get_player(player_tag)

            data.append({
                'timestamp': match.timestamp,
                'type': match.type,
                'result': result.value,
                'is_win': 1 if result == MatchResult.WIN else 0,
                'crowns': player.crowns if player else 0,
                'arena': match.arena,
            })

        return pd.DataFrame(data)

    def _draw_gauge(self, ax, value: float, title: str) -> None:
        """Draw a gauge chart."""
        # Create gauge using a partial pie
        colors_gauge = ['#ff4444', '#ffaa00', '#00ff88']
        values = [33.3, 33.3, 33.4]

        ax.pie(
            values, colors=colors_gauge, startangle=180,
            counterclock=False, wedgeprops=dict(width=0.3)
        )

        # Add center circle
        centre_circle = plt.Circle((0, 0), 0.55, fc=self.COLORS['bg'])
        ax.add_patch(centre_circle)

        # Add needle
        angle = 180 - (value / 100 * 180)
        angle_rad = np.radians(angle)
        needle_length = 0.45

        ax.annotate(
            '', xy=(needle_length * np.cos(angle_rad), needle_length * np.sin(angle_rad)),
            xytext=(0, 0),
            arrowprops=dict(arrowstyle='->', color='white', lw=2)
        )

        # Add value text
        ax.text(0, -0.2, f'{value:.1f}%', ha='center', va='center',
               fontsize=16, fontweight='bold', color='white')
        ax.text(0, -0.4, title, ha='center', va='center',
               fontsize=10, color='white')

        ax.set_xlim(-1, 1)
        ax.set_ylim(-0.5, 1)
        ax.axis('off')

    def _confidence_interval(self, data: pd.Series, confidence: float = 0.95) -> str:
        """Calculate confidence interval for win rate."""
        n = len(data)
        mean = data.mean()
        std_err = data.std() / np.sqrt(n)
        z = 1.96  # 95% confidence

        lower = (mean - z * std_err) * 100
        upper = (mean + z * std_err) * 100

        return f"[{lower:.1f}% - {upper:.1f}%]"

    def _fig_to_bytes(self, fig) -> io.BytesIO:
        """Convert matplotlib figure to bytes buffer."""
        buf = io.BytesIO()
        fig.savefig(buf, format='png', dpi=150, bbox_inches='tight',
                   facecolor=fig.get_facecolor(), edgecolor='none')
        buf.seek(0)
        plt.close(fig)
        return buf
