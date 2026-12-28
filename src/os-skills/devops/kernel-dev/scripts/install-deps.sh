#!/bin/bash
# install-deps.sh - Install kernel development dependencies automatically
# Usage: sudo ./install-deps.sh

set -eo pipefail

GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

OS_RELEASE_FILE="/etc/os-release"

usage() {
    printf '%s\n' \
        'Usage: sudo ./install-deps.sh [-h|--help]' \
        '' \
        'Install kernel development dependencies with apt-get, dnf or yum.' \
        'Verify the Kbuild directory for the running kernel.'
}

validate_architecture() {
    local arch=$1
    case "$arch" in
        x86_64|aarch64)
            return 0
            ;;
        *)
            echo "Unsupported architecture: $arch" >&2
            echo "Supported: x86_64, aarch64" >&2
            return 1
            ;;
    esac
}

verify_build_dir() {
    local build_dir=$1
    build_dir_issue=""
    if [ -d "$build_dir" ] && [ -r "$build_dir" ] && [ -x "$build_dir" ] && [ -f "$build_dir/Makefile" ] && [ -r "$build_dir/Makefile" ]; then
        echo -e "${GREEN}✓ Kernel build directory verified${NC}"
        return 0
    elif [ -L "$build_dir" ] && [ ! -e "$build_dir" ]; then
        build_dir_issue="Kernel build directory symlink is broken"
    elif [ -d "$build_dir" ] && { [ ! -r "$build_dir" ] || [ ! -x "$build_dir" ]; }; then
        build_dir_issue="Kernel build directory is not accessible"
    elif [ -d "$build_dir" ] && [ -L "$build_dir/Makefile" ] && [ ! -e "$build_dir/Makefile" ]; then
        build_dir_issue="Kernel build directory has a broken Kbuild Makefile symlink"
    elif [ -d "$build_dir" ] && [ -f "$build_dir/Makefile" ] && [ ! -r "$build_dir/Makefile" ]; then
        build_dir_issue="Kernel build directory Kbuild Makefile is not readable"
    elif [ -d "$build_dir" ]; then
        build_dir_issue="Kernel build directory is missing Kbuild Makefile"
    elif [ -e "$build_dir" ]; then
        build_dir_issue="Kernel build path is not a directory"
    else
        build_dir_issue="Kernel build directory not found"
    fi
    echo -e "${YELLOW}⚠ ${build_dir_issue}: ${build_dir}${NC}"
    return 1
}

report_incomplete_install() {
    local issue=$1 build_dir=$2
    echo "========================================"
    echo "  Installation Incomplete"
    echo "========================================"
    echo ""
    echo "${issue}:"
    echo "  ${build_dir}"
    echo ""
    echo "Install the matching kernel packages (${KERNEL_PACKAGES[*]}),"
    echo "then run './check-env.sh' to verify the environment."
}

while [ $# -gt 0 ]; do
    case "$1" in
        -h|--help) usage; exit 0 ;;
        --) shift; [ $# -eq 0 ] && break
            echo "Error: unexpected argument: $1" >&2; usage >&2; exit 2 ;;
        -*) echo "Error: unknown option: $1" >&2; usage >&2; exit 2 ;;
        *)  echo "Error: unexpected argument: $1" >&2; usage >&2; exit 2 ;;
    esac
done

# shellcheck source-path=SCRIPTDIR source=packages.sh
source "$(dirname -- "${BASH_SOURCE[0]}")/packages.sh"

echo "========================================"
echo "  Installing Kernel Development Dependencies"
echo "========================================"
echo ""

# Detect architecture and kernel version
if ! ARCH=$(LC_ALL=C uname -m 2>/dev/null); then
    echo "Error: failed to detect host architecture (uname -m failed)." >&2
    exit 1
fi
ARCH="${ARCH%%$'\n'*}"
ARCH="${ARCH%$'\r'}"
if [[ ! "$ARCH" =~ ^[A-Za-z0-9._-]+$ ]]; then
    echo "Error: invalid host architecture from uname -m: '$ARCH'" >&2
    exit 1
fi
validate_architecture "$ARCH" || exit 1

if ! KERNEL_VER=$(LC_ALL=C uname -r 2>/dev/null); then
    echo "Error: failed to detect running kernel version (uname -r failed)." >&2
    exit 1
fi
KERNEL_VER="${KERNEL_VER%%$'\n'*}"
KERNEL_VER="${KERNEL_VER%$'\r'}"
if ! is_valid_kernel_ver "$KERNEL_VER"; then
    echo "Error: invalid running kernel version from uname -r: '$KERNEL_VER'" >&2
    exit 1
fi

echo "System Information:"
echo "  Architecture: $ARCH"
echo "  Kernel:       $KERNEL_VER"
echo ""

# Check if running as root
if [ "$EUID" -ne 0 ]; then 
    echo -e "${YELLOW}Please run as root (use sudo)${NC}"
    exit 1
fi

SUDO_CMD=""
PKG_MGR=$(detect_package_manager) || exit 1
set_package_lists
if [ "$PKG_MGR" != apt-get ] && ! is_alinux_os_release "$OS_RELEASE_FILE"; then
    echo -e "${YELLOW}Warning: Not an Alinux4 system. Proceeding anyway...${NC}"
fi

update_package_index || exit $?
echo "Installing common dependencies..."
rc=0
install_packages "${COMMON_PACKAGES[@]}" || rc=$?
if [ "$rc" -ne 0 ]; then
    echo "Error: failed to install common dependencies via $PKG_MGR." >&2
    exit "$rc"
fi

echo -e "${GREEN}✓ Common dependencies installed${NC}"
echo ""

echo "Installing kernel development packages..."
rc=0
install_packages "${KERNEL_PACKAGES[@]}" || rc=$?
if [ "$rc" -ne 0 ]; then
    echo "Error: failed to install kernel development packages (${KERNEL_PACKAGES[*]}) via $PKG_MGR." >&2
    exit "$rc"
fi

echo -e "${GREEN}✓ Kernel development packages installed${NC}"
echo ""

# Verify installation
echo "Verifying installation..."
BUILD_DIR="/lib/modules/$KERNEL_VER/build"
if ! verify_build_dir "$BUILD_DIR"; then
    echo ""
    # Package installation can succeed while the build
    # directory is still absent (no matching package, a custom kernel, or a
    # container without /lib/modules). Claiming completion here sends the user
    # to a build that cannot work, so fail the way check-env/setup/verify-env do.
    report_incomplete_install "$build_dir_issue" "$BUILD_DIR"
    exit 1
fi
echo ""
echo "========================================"
echo "  Installation Complete!"
echo "========================================"
echo ""
echo "You can now compile kernel modules."
echo "Run './check-env.sh' to verify the environment."
