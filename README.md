# GitHub Repository Analyzer

A comprehensive Python tool to analyze GitHub repositories and provide meaningful statistics about repository health, activity, and contributor engagement.

![Python Version](https://img.shields.io/badge/python-3.8%2B-blue.svg)
![License](https://img.shields.io/badge/license-MIT-green.svg)

## 🚀 Features

### 📊 Core Analytics
- **Repository Metrics**: Stars, forks, watchers, language, size, creation/update dates
- **Activity Analysis**: Commit frequency over 30/90/365 day periods
- **Contributor Insights**: Total contributors, active contributors, top contributors by contributions
- **Pull Request Metrics**: Total/open/closed/merged PRs with average close times
- **Issue Tracking**: Total/open/closed issues with average resolution times

### 🏥 Health Indicators
- **Documentation**: README, contributing guide, code of conduct presence
- **Governance**: License, security policy, branch protection status
- **Health Scores**: Commit frequency, maintenance, and community engagement (0-10 scale)

### 🎨 Rich Output
- Beautiful terminal output with tables and color coding
- JSON output option for programmatic use
- Progress indicators during analysis
- Health ratings with emoji indicators

### 🔧 Technical Features
- **Async GitHub API client** with rate limiting and error handling
- **Modular architecture** with separate classes for different concerns
- **Python 3.13 compatible** with modern async/await patterns
- **Comprehensive error handling** for API failures and edge cases

## 📦 Installation

1. **Clone the repository:**
   ```bash
   git clone https://github.com/YOUR_USERNAME/github-repo-analyzer.git
   cd github-repo-analyzer
   ```

2. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

## 🔑 Authentication

While the tool works without authentication, using a GitHub personal access token is highly recommended for better rate limits and access to private repositories.

### Getting a GitHub Token

1. Go to GitHub Settings → Developer settings → Personal access tokens
2. Click "Generate new token (classic)"
3. Select scopes:
   - For **public repos**: `public_repo`
   - For **private repos**: `repo`
   - For **organizations**: `read:org`
4. Copy the generated token

### Using the Token

**Option 1: Command line flag**
```bash
python github_repo_analyzer.py owner/repo --token ghp_xxxxxxxxxxxxxxxxxxxx
```

**Option 2: Environment variable**
```bash
export GITHUB_TOKEN=ghp_xxxxxxxxxxxxxxxxxxxx
python github_repo_analyzer.py owner/repo
```

## 🚀 Usage

### Basic Examples

**Analyze a public repository:**
```bash
python github_repo_analyzer.py microsoft/vscode
```

**Analyze with authentication:**
```bash
python github_repo_analyzer.py microsoft/vscode --token ghp_xxxxxxxxxxxxxxxxxxxx
```

**Analyze a private repository:**
```bash
python github_repo_analyzer.py myorg/private-repo --token ghp_xxxxxxxxxxxxxxxxxxxx
```

**Get JSON output:**
```bash
python github_repo_analyzer.py microsoft/vscode --output json
```

### Command Line Options

```bash
python github_repo_analyzer.py [OPTIONS] REPOSITORY

Arguments:
  REPOSITORY    Repository in format 'owner/repo' (e.g., 'microsoft/vscode')

Options:
  --token TEXT              GitHub personal access token
  --output [console|json]   Output format (default: console)
  --help                   Show help message
```

## 📊 Sample Output

The tool provides comprehensive analysis including:

### 📈 Basic Metrics
- ⭐ Stars, 🍴 Forks, 👀 Watchers
- 🐛 Open Issues, 💾 Language, 📦 Size
- 📅 Creation Date, 🔄 Last Push

### ⚡ Activity Metrics
- Commits in last 30/90/365 days
- Contributor activity patterns
- Repository maintenance frequency

### 👥 Contributors
- Total and active contributor counts
- Top contributors by contribution count
- Community engagement levels

### 🔀 Pull Requests & 🐛 Issues
- Open/closed/merged statistics
- Average resolution times
- Project health indicators

### 🏥 Repository Health
- ✅ Documentation completeness
- ✅ Governance indicators
- 📊 Health scores with ratings

## 🏗️ Architecture

The tool is built with a modular architecture:

- **`GitHubAPIClient`**: Handles API communication with rate limiting
- **`GitHubRepoAnalyzer`**: Core analysis logic and data processing
- **`RepoStats`**: Data structure for repository statistics
- **`RepoStatsFormatter`**: Beautiful output formatting and display

## 🤝 Contributing

Contributions are welcome! Please feel free to submit a Pull Request. For major changes, please open an issue first to discuss what you would like to change.

1. Fork the repository
2. Create your feature branch (`git checkout -b feature/AmazingFeature`)
3. Commit your changes (`git commit -m 'Add some AmazingFeature'`)
4. Push to the branch (`git push origin feature/AmazingFeature`)
5. Open a Pull Request

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## 🐛 Issues and Support

If you encounter any issues or have questions, please file an issue on the [GitHub Issues](https://github.com/YOUR_USERNAME/github-repo-analyzer/issues) page.

## 🔧 Requirements

- Python 3.8 or higher
- `aiohttp` >= 3.9.0
- `rich` >= 13.0.0

## 📈 Rate Limits

- **Without token**: 60 requests per hour
- **With token**: 5,000 requests per hour
- **Enterprise**: Higher limits available

For large repositories or frequent usage, using a personal access token is strongly recommended.

---

**Built with ❤️ for the GitHub community**