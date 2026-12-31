include $(TOPDIR)/rules.mk

PKG_NAME:=b43-next-h500s
PKG_RELEASE:=3
PKG_LICENSE:=GPL-2.0-only

# b43-next de aleferri en el commit probado; los cambios del H500-s van en patches/
# (SPROM del SoC desde fichero y MAC del DT, radio 2057 rev 12, nphy_ht, ampdu_tx).
PKG_SOURCE_PROTO:=git
PKG_SOURCE_URL:=https://github.com/aleferri/b43-next.git
PKG_SOURCE_DATE:=2026-12-13
PKG_SOURCE_VERSION:=2a16d656e29043b9975594750e0616df76921fa7
PKG_MIRROR_HASH:=skip

STAMP_CONFIGURED_DEPENDS := $(STAGING_DIR)/usr/include/mac80211-backport/backport/autoconf.h

include $(INCLUDE_DIR)/kernel.mk
include $(INCLUDE_DIR)/package.mk

define KernelPackage/b43-next-h500s
  SUBMENU:=Wireless Drivers
  TITLE:=b43-next for the integrated 2.4 GHz Wi-Fi of the BCM63268 (Sercomm H500-s)
  DEPENDS:=+kmod-mac80211 +kmod-lib-cordic @TARGET_bmips
  CONFLICTS:=kmod-b43
  FILES:=$(PKG_BUILD_DIR)/b43-next.ko
  AUTOLOAD:=$(call AutoProbe,b43-next)
  MODPARAMS.b43-next:=nphy_ht=1 rx_uncached=0
endef

define KernelPackage/b43-next-h500s/description
 b43-next (aleferri) with its own bcma bus and the BCM6362 SoC host, built
 for the N-PHY only, with the H500-s patches. The microcode and the SPROM
 image are not included: extract them from your own router's Vodafone
 firmware with tools/extract_firmware.py and put them in /lib/firmware/b43.
endef

NOSTDINC_FLAGS := \
	$(KERNEL_NOSTDINC_FLAGS) \
	-I$(STAGING_DIR)/usr/include/mac80211-backport/uapi \
	-I$(STAGING_DIR)/usr/include/mac80211-backport \
	-I$(STAGING_DIR)/usr/include/mac80211/uapi \
	-I$(STAGING_DIR)/usr/include/mac80211 \
	-include backport/autoconf.h \
	-include backport/backport.h

PKG_MAKE_FLAGS := CONFIG_MAC80211=m CONFIG_MMC= B43_NEXT_PHYS=n
ifdef CONFIG_LEDS_TRIGGERS
  PKG_MAKE_FLAGS += CONFIG_MAC80211_LEDS=y
endif

define Build/Compile
	+$(KERNEL_MAKE) $(PKG_JOBS) \
		$(PKG_MAKE_FLAGS) \
		M="$(PKG_BUILD_DIR)" \
		NOSTDINC_FLAGS="$(NOSTDINC_FLAGS)" \
		modules
endef

define KernelPackage/b43-next-h500s/install
	$(INSTALL_DIR) $(1)/lib/firmware/b43 $(1)/etc/uci-defaults
	$(INSTALL_DATA) ./files/b43-next-h500s.uci-defaults $(1)/etc/uci-defaults/91-b43-next-h500s
endef

$(eval $(call KernelPackage,b43-next-h500s))
