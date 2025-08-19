# Contributing to 3D Dimensions Capture

Thank you for your interest in contributing to this project! This document provides guidelines for contributing.

## Development Setup

### Prerequisites
- Python 3.8+
- Git
- Virtual environment tools

### Setup Steps
1. Fork the repository on GitHub: https://github.com/ussdeveloper/3d-dimensions-capture
2. Clone your fork:
   ```bash
   git clone https://github.com/your-username/3d-dimensions-capture.git
   cd 3d-dimensions-capture
   ```
3. Create virtual environment:
   ```bash
   python -m venv .venv
   source .venv/bin/activate  # Linux/macOS
   .venv\Scripts\activate     # Windows
   ```
4. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
5. Test the application:
   ```bash
   python app.py
   ```

## Code Standards

### Python Style
- Follow PEP 8
- Use type hints where applicable
- Maximum line length: 100 characters
- Use docstrings for all public methods

### Documentation
- Update `RECORD_CHANGE.md` for all meaningful changes
- Add comments for complex algorithms
- Update README.md for user-visible changes

### Git Workflow
1. Create feature branch: `git checkout -b feature/your-feature-name`
2. Make changes in small, logical commits
3. Write descriptive commit messages (imperative mood, ≤72 chars)
4. Update documentation
5. Test thoroughly
6. Submit pull request

### Commit Message Format
```
scope: brief description

Longer explanation if needed.

- Bullet points for multiple changes
- Reference issues: fixes #123
```

Examples:
- `ui: add circle contour drawing tool`
- `stl: fix mesh triangulation for complex polygons`
- `docs: update installation instructions`

## Testing

### Manual Testing Checklist
- [ ] Application launches without errors
- [ ] Image loading works (PNG, JPG, BMP)
- [ ] Quad tool adjusts correctly
- [ ] Rectify applies perspective correction
- [ ] Set Size calibration works with loupe
- [ ] All contour modes work (polygon, circle, ellipse, rectangle)
- [ ] Layer panel hide/show/delete functions
- [ ] STL export generates valid files
- [ ] STL preview displays (or fallback works)

### Code Quality
- Run basic syntax check: `python -m py_compile app.py`
- Test with different image sizes and types
- Verify error handling with invalid inputs

## Architecture Guidelines

### Code Organization
- Keep single-file architecture for simplicity
- Separate concerns with clear class boundaries
- Use composition over inheritance
- Implement defensive programming practices

### UI Guidelines
- Maintain consistent visual design
- Provide immediate feedback for user actions
- Include helpful tooltips and error messages
- Support keyboard shortcuts

### Performance
- Target smooth operation up to 12MP images
- Optimize for typical use cases (5-10 contours)
- Use efficient algorithms for geometry operations

## Issue Reporting

### Bug Reports
Include:
- Operating system and version
- Python version
- Steps to reproduce
- Expected vs actual behavior
- Screenshots if UI-related
- Console output if available

### Feature Requests
Include:
- Clear description of the feature
- Use case explanation
- Proposed UI/UX approach
- Any relevant technical considerations

## Pull Request Process

1. **Create Issue**: Discuss significant changes in an issue first
2. **Branch**: Create feature branch from `main`
3. **Develop**: Make changes following code standards
4. **Document**: Update all relevant documentation
5. **Test**: Verify functionality manually
6. **Review**: Submit PR with clear description

### PR Description Template
```markdown
## Changes
- Brief list of changes made

## Testing
- [ ] Manual testing completed
- [ ] No new console errors
- [ ] Documentation updated

## Related Issues
Fixes #123

## Screenshots
(If UI changes)
```

## Code Review Guidelines

### For Reviewers
- Check functionality, not just code style
- Test changes locally when possible
- Provide constructive feedback
- Approve promptly if changes are good

### For Contributors
- Respond to feedback promptly
- Make requested changes in separate commits
- Ask questions if feedback is unclear
- Be open to suggestions

## Release Process

### Version Numbering
- Major.Minor.Patch (semantic versioning)
- Major: Breaking changes
- Minor: New features
- Patch: Bug fixes

### Release Checklist
- [ ] All tests pass
- [ ] Documentation updated
- [ ] RECORD_CHANGE.md updated
- [ ] Version bumped
- [ ] Git tag created
- [ ] Release notes written

## Getting Help

### Communication
- GitHub Issues: Bug reports and feature requests
- GitHub Discussions: Questions and general discussion
- Code Comments: Implementation-specific questions

### Resources
- [PySide6 Documentation](https://doc.qt.io/qtforpython/)
- [OpenCV Python Tutorials](https://docs.opencv.org/4.x/d6/d00/tutorial_py_root.html)
- [trimesh Documentation](https://trimsh.org/)
- [Shapely Documentation](https://shapely.readthedocs.io/)

## Recognition

Contributors will be acknowledged in:
- README.md contributor section
- Release notes for significant contributions
- Code comments for specific implementations

Thank you for contributing to 3D Dimensions Capture!