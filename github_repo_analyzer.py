#!/usr/bin/env python3
"""
GitHub Repository Statistics Analyzer

A comprehensive tool to analyze GitHub repositories and provide meaningful
statistics about repository health, activity, and contributor engagement.

Usage:
    python github_repo_analyzer.py owner/repo [--token TOKEN]

Example:
    python github_repo_analyzer.py microsoft/vscode --token ghp_xxxxxxxxxxxx
"""

import argparse
import asyncio
import json
import os
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse

import aiohttp
from rich.console import Console
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.table import Table
from rich.text import Text


@dataclass
class RepoStats:
    """Container for repository statistics."""

    # Basic repository info
    name: str
    full_name: str
    description: str
    stars: int
    forks: int
    watchers: int
    open_issues: int
    language: str
    size: int
    created_at: datetime
    updated_at: datetime
    pushed_at: datetime

    # Activity metrics
    total_commits: int
    commits_last_30_days: int
    commits_last_90_days: int
    commits_last_year: int

    # Contributor metrics
    total_contributors: int
    active_contributors_30_days: int
    active_contributors_90_days: int
    top_contributors: List[Tuple[str, int]]

    # Pull request metrics
    total_prs: int
    open_prs: int
    closed_prs: int
    merged_prs: int
    avg_pr_close_time_days: float

    # Issue metrics
    total_issues: int
    open_issues_count: int
    closed_issues: int
    avg_issue_close_time_days: float

    # Health metrics
    has_readme: bool
    has_license: bool
    has_contributing_guide: bool
    has_code_of_conduct: bool
    has_security_policy: bool
    default_branch_protected: bool

    # Activity patterns
    commit_frequency_score: float
    maintenance_score: float
    community_engagement_score: float


class GitHubAPIClient:
    """Async GitHub API client with rate limiting and error handling."""

    BASE_URL = "https://api.github.com"

    def __init__(self, token: Optional[str] = None):
        self.token = token
        self.session: Optional[aiohttp.ClientSession] = None
        self.rate_limit_remaining = 5000
        self.rate_limit_reset = datetime.now()

    async def __aenter__(self):
        headers = {
            "Accept": "application/vnd.github.v3+json",
            "User-Agent": "GitHub-Repo-Analyzer/1.0"
        }
        if self.token:
            headers["Authorization"] = f"token {self.token}"

        self.session = aiohttp.ClientSession(headers=headers)
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self.session:
            await self.session.close()

    async def _make_request(self, endpoint: str, params: Optional[Dict] = None) -> Dict[str, Any]:
        """Make an API request with rate limiting and error handling."""
        if not self.session:
            raise RuntimeError("Client session not initialized")

        url = f"{self.BASE_URL}/{endpoint.lstrip('/')}"

        # Check rate limiting
        if self.rate_limit_remaining <= 10 and datetime.now() < self.rate_limit_reset:
            wait_time = (self.rate_limit_reset - datetime.now()).total_seconds() + 1
            print(f"Rate limit approaching, waiting {wait_time:.1f} seconds...")
            await asyncio.sleep(wait_time)

        async with self.session.get(url, params=params) as response:
            # Update rate limit info
            self.rate_limit_remaining = int(response.headers.get('X-RateLimit-Remaining', 0))
            if 'X-RateLimit-Reset' in response.headers:
                self.rate_limit_reset = datetime.fromtimestamp(
                    int(response.headers['X-RateLimit-Reset'])
                )

            if response.status == 404:
                raise ValueError(f"Repository not found or not accessible: {endpoint}")
            elif response.status == 403:
                if 'rate limit' in (await response.text()).lower():
                    raise RuntimeError("Rate limit exceeded. Please wait or provide a GitHub token.")
                else:
                    raise RuntimeError("Access forbidden. Check your token permissions.")
            elif response.status == 409:
                # Handle empty repository (no commits)
                response_text = await response.text()
                if 'empty' in response_text.lower():
                    return []  # Return empty list for empty repositories
                else:
                    raise RuntimeError(f"GitHub API error {response.status}: {response_text}")
            elif response.status != 200:
                raise RuntimeError(f"GitHub API error {response.status}: {await response.text()}")

            return await response.json()

    async def get_paginated(self, endpoint: str, params: Optional[Dict] = None,
                          max_pages: int = 10) -> List[Dict[str, Any]]:
        """Get paginated results from GitHub API."""
        results = []
        page = 1
        params = params or {}
        params['per_page'] = 100

        while page <= max_pages:
            params['page'] = page
            data = await self._make_request(endpoint, params)

            if not data or (isinstance(data, list) and len(data) == 0):
                break

            if isinstance(data, list):
                results.extend(data)
                if len(data) < 100:  # Last page
                    break
            else:
                results.append(data)
                break

            page += 1

        return results


class GitHubRepoAnalyzer:
    """Main analyzer class for GitHub repository statistics."""

    def __init__(self, client: GitHubAPIClient, console: Console):
        self.client = client
        self.console = console

    async def analyze_repository(self, repo_path: str) -> RepoStats:
        """Analyze a GitHub repository and return comprehensive statistics."""
        owner, repo = self._parse_repo_path(repo_path)

        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=self.console,
            transient=True
        ) as progress:

            # Fetch basic repository info
            task = progress.add_task("Fetching repository information...", total=None)
            repo_data = await self.client._make_request(f"repos/{owner}/{repo}")

            # Fetch additional data concurrently
            progress.update(task, description="Analyzing repository activity...")

            # Fetch data sequentially to avoid overwhelming the API
            commits_data = await self._get_commits_analysis(owner, repo)
            progress.update(task, description="Analyzing contributors...")

            contributors_data = await self._get_contributors_analysis(owner, repo)
            progress.update(task, description="Analyzing pull requests...")

            pulls_data = await self._get_pulls_analysis(owner, repo)
            progress.update(task, description="Analyzing issues...")

            issues_data = await self._get_issues_analysis(owner, repo)
            progress.update(task, description="Checking repository health...")

            health_data = await self._get_repository_health(owner, repo)

            progress.update(task, description="Calculating health metrics...")

            # Calculate derived metrics
            health_metrics = self._calculate_health_metrics(
                repo_data, commits_data, contributors_data, pulls_data, issues_data
            )

            # Combine all data into RepoStats
            stats = RepoStats(
                # Basic info
                name=repo_data['name'],
                full_name=repo_data['full_name'],
                description=repo_data.get('description', ''),
                stars=repo_data['stargazers_count'],
                forks=repo_data['forks_count'],
                watchers=repo_data['watchers_count'],
                open_issues=repo_data['open_issues_count'],
                language=repo_data.get('language', 'Unknown'),
                size=repo_data['size'],
                created_at=datetime.fromisoformat(repo_data['created_at'].replace('Z', '+00:00')),
                updated_at=datetime.fromisoformat(repo_data['updated_at'].replace('Z', '+00:00')),
                pushed_at=datetime.fromisoformat(repo_data['pushed_at'].replace('Z', '+00:00')) if repo_data.get('pushed_at') else datetime.fromisoformat(repo_data['created_at'].replace('Z', '+00:00')),

                # Activity metrics
                **commits_data,

                # Contributor metrics
                **contributors_data,

                # PR metrics
                **pulls_data,

                # Issue metrics
                **issues_data,

                # Health metrics
                **health_data,
                **health_metrics
            )

            progress.update(task, description="Analysis complete!")

        return stats

    def _parse_repo_path(self, repo_path: str) -> Tuple[str, str]:
        """Parse repository path in format 'owner/repo'."""
        if '/' not in repo_path:
            raise ValueError("Repository path must be in format 'owner/repo'")

        parts = repo_path.split('/')
        if len(parts) != 2:
            raise ValueError("Repository path must be in format 'owner/repo'")

        return parts[0], parts[1]

    async def _get_commits_analysis(self, owner: str, repo: str) -> Dict[str, int]:
        """Analyze commit activity over different time periods."""
        from datetime import timezone
        now = datetime.now(timezone.utc)
        thirty_days_ago = now - timedelta(days=30)
        ninety_days_ago = now - timedelta(days=90)
        one_year_ago = now - timedelta(days=365)

        # Get commits from the last year
        try:
            commits = await self.client.get_paginated(
                f"repos/{owner}/{repo}/commits",
                params={'since': one_year_ago.isoformat()},
                max_pages=10  # Limit to avoid excessive API calls
            )
        except Exception:
            # If we can't get commits (empty repo), return zero values
            commits = []

        commits_30_days = 0
        commits_90_days = 0
        commits_year = len(commits)

        for commit in commits:
            try:
                commit_date = datetime.fromisoformat(
                    commit['commit']['author']['date'].replace('Z', '+00:00')
                )
                if commit_date >= thirty_days_ago:
                    commits_30_days += 1
                if commit_date >= ninety_days_ago:
                    commits_90_days += 1
            except (KeyError, ValueError):
                # Skip malformed commit data
                continue

        return {
            'total_commits': len(commits),  # This is last year's commits, not total
            'commits_last_30_days': commits_30_days,
            'commits_last_90_days': commits_90_days,
            'commits_last_year': commits_year,
        }

    async def _get_contributors_analysis(self, owner: str, repo: str) -> Dict[str, Any]:
        """Analyze contributor activity and engagement."""
        try:
            contributors = await self.client.get_paginated(
                f"repos/{owner}/{repo}/contributors",
                max_pages=3
            )
        except Exception:
            # If we can't get contributors (empty repo), use empty list
            contributors = []

        # Get recent commits to analyze active contributors
        from datetime import timezone
        now = datetime.now(timezone.utc)
        thirty_days_ago = now - timedelta(days=30)
        ninety_days_ago = now - timedelta(days=90)

        try:
            recent_commits = await self.client.get_paginated(
                f"repos/{owner}/{repo}/commits",
                params={'since': ninety_days_ago.isoformat()},
                max_pages=5
            )
        except Exception:
            # If we can't get commits (empty repo), use empty list
            recent_commits = []

        # Count active contributors
        contributors_30_days = set()
        contributors_90_days = set()

        for commit in recent_commits:
            try:
                commit_date = datetime.fromisoformat(
                    commit['commit']['author']['date'].replace('Z', '+00:00')
                )
                author = commit['commit']['author']['name']

                if commit_date >= thirty_days_ago:
                    contributors_30_days.add(author)
                if commit_date >= ninety_days_ago:
                    contributors_90_days.add(author)
            except (KeyError, ValueError):
                # Skip malformed commit data
                continue

        # Top contributors
        top_contributors = [(c['login'], c['contributions']) for c in contributors[:10]]

        return {
            'total_contributors': len(contributors),
            'active_contributors_30_days': len(contributors_30_days),
            'active_contributors_90_days': len(contributors_90_days),
            'top_contributors': top_contributors,
        }

    async def _get_pulls_analysis(self, owner: str, repo: str) -> Dict[str, Any]:
        """Analyze pull request metrics."""
        # Get recent PRs for analysis
        open_prs = await self.client.get_paginated(
            f"repos/{owner}/{repo}/pulls",
            params={'state': 'open'},
            max_pages=2
        )

        closed_prs = await self.client.get_paginated(
            f"repos/{owner}/{repo}/pulls",
            params={'state': 'closed'},
            max_pages=3
        )

        merged_prs = [pr for pr in closed_prs if pr.get('merged_at')]

        # Calculate average close time
        close_times = []
        for pr in closed_prs[:50]:  # Sample recent PRs
            if pr.get('closed_at'):
                created = datetime.fromisoformat(pr['created_at'].replace('Z', '+00:00'))
                closed = datetime.fromisoformat(pr['closed_at'].replace('Z', '+00:00'))
                close_times.append((closed - created).total_seconds() / 86400)  # days

        avg_close_time = sum(close_times) / len(close_times) if close_times else 0

        return {
            'total_prs': len(open_prs) + len(closed_prs),
            'open_prs': len(open_prs),
            'closed_prs': len(closed_prs),
            'merged_prs': len(merged_prs),
            'avg_pr_close_time_days': round(avg_close_time, 1),
        }

    async def _get_issues_analysis(self, owner: str, repo: str) -> Dict[str, Any]:
        """Analyze issue metrics."""
        # Get recent issues
        open_issues = await self.client.get_paginated(
            f"repos/{owner}/{repo}/issues",
            params={'state': 'open'},
            max_pages=2
        )

        closed_issues = await self.client.get_paginated(
            f"repos/{owner}/{repo}/issues",
            params={'state': 'closed'},
            max_pages=3
        )

        # Filter out pull requests (GitHub API includes PRs in issues)
        open_issues = [i for i in open_issues if not i.get('pull_request')]
        closed_issues = [i for i in closed_issues if not i.get('pull_request')]

        # Calculate average close time
        close_times = []
        for issue in closed_issues[:50]:  # Sample recent issues
            if issue.get('closed_at'):
                created = datetime.fromisoformat(issue['created_at'].replace('Z', '+00:00'))
                closed = datetime.fromisoformat(issue['closed_at'].replace('Z', '+00:00'))
                close_times.append((closed - created).total_seconds() / 86400)  # days

        avg_close_time = sum(close_times) / len(close_times) if close_times else 0

        return {
            'total_issues': len(open_issues) + len(closed_issues),
            'open_issues_count': len(open_issues),
            'closed_issues': len(closed_issues),
            'avg_issue_close_time_days': round(avg_close_time, 1),
        }

    async def _get_repository_health(self, owner: str, repo: str) -> Dict[str, bool]:
        """Check repository health indicators."""
        try:
            # Check for community files
            community_files = {}
            files_to_check = [
                ('README.md', 'has_readme'),
                ('LICENSE', 'has_license'),
                ('CONTRIBUTING.md', 'has_contributing_guide'),
                ('CODE_OF_CONDUCT.md', 'has_code_of_conduct'),
                ('SECURITY.md', 'has_security_policy'),
            ]

            for filename, key in files_to_check:
                try:
                    await self.client._make_request(f"repos/{owner}/{repo}/contents/{filename}")
                    community_files[key] = True
                except:
                    community_files[key] = False

            # Check branch protection (simplified)
            try:
                repo_data = await self.client._make_request(f"repos/{owner}/{repo}")
                default_branch = repo_data['default_branch']
                await self.client._make_request(f"repos/{owner}/{repo}/branches/{default_branch}/protection")
                community_files['default_branch_protected'] = True
            except:
                community_files['default_branch_protected'] = False

            return community_files

        except Exception:
            return {
                'has_readme': False,
                'has_license': False,
                'has_contributing_guide': False,
                'has_code_of_conduct': False,
                'has_security_policy': False,
                'default_branch_protected': False,
            }

    def _calculate_health_metrics(self, repo_data: Dict, commits_data: Dict,
                                contributors_data: Dict, pulls_data: Dict,
                                issues_data: Dict) -> Dict[str, float]:
        """Calculate derived health and activity metrics."""

        # Commit frequency score (0-10)
        commits_30_days = commits_data['commits_last_30_days']
        commit_frequency_score = min(10, commits_30_days / 3)  # 30+ commits/month = 10

        # Maintenance score based on recent activity and health indicators
        from datetime import timezone

        # Handle case where repository has never been pushed to (empty repo)
        if repo_data.get('pushed_at'):
            pushed_at = datetime.fromisoformat(repo_data['pushed_at'].replace('Z', '+00:00'))
        else:
            pushed_at = datetime.fromisoformat(repo_data['created_at'].replace('Z', '+00:00'))

        days_since_push = (datetime.now(timezone.utc) - pushed_at).days

        recency_score = max(0, 10 - (days_since_push / 7))  # Recent activity
        maintenance_score = min(10, recency_score)

        # Community engagement score
        stars = repo_data['stargazers_count']
        forks = repo_data['forks_count']
        contributors = contributors_data['total_contributors']

        engagement_score = min(10, (
            min(5, stars / 100) +  # Stars contribution
            min(3, forks / 20) +   # Forks contribution
            min(2, contributors / 10)  # Contributors contribution
        ))

        return {
            'commit_frequency_score': round(commit_frequency_score, 1),
            'maintenance_score': round(maintenance_score, 1),
            'community_engagement_score': round(engagement_score, 1),
        }


class RepoStatsFormatter:
    """Format and display repository statistics in a beautiful way."""

    def __init__(self, console: Console):
        self.console = console

    def display_stats(self, stats: RepoStats):
        """Display comprehensive repository statistics."""

        # Main header
        self.console.print(Panel(
            f"[bold blue]{stats.full_name}[/bold blue]\n"
            f"[dim]{stats.description}[/dim]",
            title="📊 Repository Analysis",
            border_style="blue"
        ))

        # Basic metrics table
        basic_table = Table(title="📈 Basic Metrics", show_header=False)
        basic_table.add_column("Metric", style="cyan")
        basic_table.add_column("Value", style="white")

        basic_table.add_row("⭐ Stars", f"{stats.stars:,}")
        basic_table.add_row("🍴 Forks", f"{stats.forks:,}")
        basic_table.add_row("👀 Watchers", f"{stats.watchers:,}")
        basic_table.add_row("🐛 Open Issues", f"{stats.open_issues:,}")
        basic_table.add_row("💾 Language", stats.language)
        basic_table.add_row("📦 Size", f"{stats.size:,} KB")
        basic_table.add_row("📅 Created", stats.created_at.strftime("%Y-%m-%d"))
        basic_table.add_row("🔄 Last Push", stats.pushed_at.strftime("%Y-%m-%d"))

        # Activity metrics table
        activity_table = Table(title="⚡ Activity Metrics", show_header=False)
        activity_table.add_column("Period", style="cyan")
        activity_table.add_column("Commits", style="white")

        activity_table.add_row("Last 30 days", f"{stats.commits_last_30_days:,}")
        activity_table.add_row("Last 90 days", f"{stats.commits_last_90_days:,}")
        activity_table.add_row("Last year", f"{stats.commits_last_year:,}")

        # Contributors table
        contrib_table = Table(title="👥 Contributors", show_header=False)
        contrib_table.add_column("Metric", style="cyan")
        contrib_table.add_column("Count", style="white")

        contrib_table.add_row("Total contributors", f"{stats.total_contributors:,}")
        contrib_table.add_row("Active (30 days)", f"{stats.active_contributors_30_days:,}")
        contrib_table.add_row("Active (90 days)", f"{stats.active_contributors_90_days:,}")

        # Top contributors
        if stats.top_contributors:
            top_contrib_table = Table(title="🏆 Top Contributors")
            top_contrib_table.add_column("Rank", style="cyan")
            top_contrib_table.add_column("User", style="white")
            top_contrib_table.add_column("Contributions", style="green")

            for i, (user, contributions) in enumerate(stats.top_contributors[:5], 1):
                top_contrib_table.add_row(
                    f"{i}",
                    user,
                    f"{contributions:,}"
                )

        # Pull requests table
        pr_table = Table(title="🔀 Pull Requests", show_header=False)
        pr_table.add_column("Metric", style="cyan")
        pr_table.add_column("Count", style="white")

        pr_table.add_row("Total PRs", f"{stats.total_prs:,}")
        pr_table.add_row("Open PRs", f"{stats.open_prs:,}")
        pr_table.add_row("Merged PRs", f"{stats.merged_prs:,}")
        pr_table.add_row("Avg close time", f"{stats.avg_pr_close_time_days} days")

        # Issues table
        issues_table = Table(title="🐛 Issues", show_header=False)
        issues_table.add_column("Metric", style="cyan")
        issues_table.add_column("Count", style="white")

        issues_table.add_row("Total issues", f"{stats.total_issues:,}")
        issues_table.add_row("Open issues", f"{stats.open_issues_count:,}")
        issues_table.add_row("Closed issues", f"{stats.closed_issues:,}")
        issues_table.add_row("Avg close time", f"{stats.avg_issue_close_time_days} days")

        # Health indicators
        health_table = Table(title="🏥 Repository Health")
        health_table.add_column("Indicator", style="cyan")
        health_table.add_column("Status", style="white")

        health_indicators = [
            ("README", stats.has_readme),
            ("License", stats.has_license),
            ("Contributing Guide", stats.has_contributing_guide),
            ("Code of Conduct", stats.has_code_of_conduct),
            ("Security Policy", stats.has_security_policy),
            ("Branch Protection", stats.default_branch_protected),
        ]

        for indicator, status in health_indicators:
            health_table.add_row(
                indicator,
                "✅ Yes" if status else "❌ No"
            )

        # Health scores
        scores_table = Table(title="📊 Health Scores (0-10)")
        scores_table.add_column("Metric", style="cyan")
        scores_table.add_column("Score", style="white")
        scores_table.add_column("Rating", style="white")

        scores = [
            ("Commit Frequency", stats.commit_frequency_score),
            ("Maintenance", stats.maintenance_score),
            ("Community Engagement", stats.community_engagement_score),
        ]

        for metric, score in scores:
            if score >= 8:
                rating = "🟢 Excellent"
            elif score >= 6:
                rating = "🟡 Good"
            elif score >= 4:
                rating = "🟠 Fair"
            else:
                rating = "🔴 Poor"

            scores_table.add_row(metric, f"{score:.1f}", rating)

        # Display all tables
        tables = [basic_table, activity_table, contrib_table]
        if stats.top_contributors:
            tables.append(top_contrib_table)
        tables.extend([pr_table, issues_table, health_table, scores_table])

        for table in tables:
            self.console.print(table)
            self.console.print()


async def main():
    """Main application entry point."""
    parser = argparse.ArgumentParser(
        description="Analyze GitHub repository statistics and health metrics"
    )
    parser.add_argument(
        "repository",
        help="Repository in format 'owner/repo' (e.g., 'microsoft/vscode')"
    )
    parser.add_argument(
        "--token",
        help="GitHub personal access token (optional, but recommended for higher rate limits)",
        default=os.getenv("GITHUB_TOKEN")
    )
    parser.add_argument(
        "--output",
        choices=["console", "json"],
        default="console",
        help="Output format (default: console)"
    )

    args = parser.parse_args()

    console = Console(force_terminal=True, legacy_windows=False)

    try:
        # Validate repository format
        if "/" not in args.repository:
            console.print("[red]Error: Repository must be in format 'owner/repo'[/red]")
            sys.exit(1)

        # Initialize GitHub client
        async with GitHubAPIClient(args.token) as client:
            analyzer = GitHubRepoAnalyzer(client, console)

            # Show initial message
            console.print(f"\n[blue]Analyzing repository: [bold]{args.repository}[/bold][/blue]\n")

            # Analyze repository
            stats = await analyzer.analyze_repository(args.repository)

            # Display results
            if args.output == "json":
                # Convert stats to dictionary for JSON output
                stats_dict = {
                    field.name: getattr(stats, field.name)
                    for field in stats.__dataclass_fields__.values()
                }
                # Convert datetime objects to ISO strings
                for key, value in stats_dict.items():
                    if isinstance(value, datetime):
                        stats_dict[key] = value.isoformat()

                print(json.dumps(stats_dict, indent=2))
            else:
                formatter = RepoStatsFormatter(console)
                formatter.display_stats(stats)

    except ValueError as e:
        console.print(f"[red]Error: {e}[/red]")
        sys.exit(1)
    except RuntimeError as e:
        console.print(f"[red]API Error: {e}[/red]")
        sys.exit(1)
    except KeyboardInterrupt:
        console.print("\n[yellow]Analysis interrupted by user[/yellow]")
        sys.exit(1)
    except Exception as e:
        console.print(f"[red]Unexpected error: {e}[/red]")
        sys.exit(1)


if __name__ == "__main__":
    # Check Python version
    if sys.version_info < (3, 8):
        print("Error: This script requires Python 3.8 or higher")
        sys.exit(1)

    asyncio.run(main())